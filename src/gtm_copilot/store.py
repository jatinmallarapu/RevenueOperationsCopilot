"""SQLite transactions make review decisions, deal revisions and local writes atomic."""

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from gtm_copilot.models import Extraction


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS deals(id TEXT PRIMARY KEY, account_id TEXT NOT NULL, name TEXT NOT NULL, amount REAL NOT NULL, fields TEXT NOT NULL DEFAULT '{}', revision INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, deal_id TEXT NOT NULL, fingerprint TEXT UNIQUE, version INTEGER NOT NULL, base_revision INTEGER NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL, facts TEXT NOT NULL, metadata TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, proposal_id TEXT, actor TEXT, action TEXT, detail TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS tasks(key TEXT PRIMARY KEY, account_id TEXT, kind TEXT, status TEXT NOT NULL DEFAULT 'open');
            CREATE TABLE IF NOT EXISTS companies(domain TEXT PRIMARY KEY, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox(key TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', remote_id TEXT);
            """)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def decode(row):
        if row is None:
            raise KeyError("record not found")
        item = dict(row)
        for field in ("fields", "facts", "metadata", "payload"):
            if field in item:
                item[field] = json.loads(item[field])
        return item

    def deals(self):
        with self.connect() as c:
            return [self.decode(r) for r in c.execute("SELECT * FROM deals ORDER BY id")]

    def proposal(self, proposal_id):
        with self.connect() as c:
            return self.decode(c.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone())

    def proposals(self):
        with self.connect() as c:
            return [self.decode(r) for r in c.execute("SELECT * FROM proposals ORDER BY created_at DESC,id")]

    def propose(self, deal_id: str, notes: str, extraction: Extraction, metadata: dict):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            deal = c.execute("SELECT * FROM deals WHERE id=?", (deal_id,)).fetchone()
            if not deal:
                raise KeyError("deal not found")
            current_fields = json.loads(deal["fields"])
            extraction = Extraction(
                facts={
                    key: fact
                    for key, fact in extraction.facts.items()
                    if current_fields.get(key) != fact.value
                },
                confidence=extraction.confidence,
            )
            fingerprint = hashlib.sha256(
                json.dumps(
                    [deal_id, notes, extraction.model_dump(), deal["revision"]], sort_keys=True
                ).encode()
            ).hexdigest()
            prior = c.execute("SELECT * FROM proposals WHERE fingerprint=?", (fingerprint,)).fetchone()
            if prior:
                return self.decode(prior)
            pid = uuid.uuid4().hex
            metadata = {**metadata, "before": json.loads(deal["fields"])}
            c.execute(
                "INSERT INTO proposals(id,deal_id,fingerprint,version,base_revision,status,notes,facts,metadata) VALUES(?,?,?,1,?,'pending',?,?,?)",
                (
                    pid,
                    deal_id,
                    fingerprint,
                    deal["revision"],
                    notes,
                    json.dumps(extraction.model_dump()["facts"]),
                    json.dumps(metadata),
                ),
            )
            c.execute(
                "INSERT INTO audit(proposal_id,actor,action,detail) VALUES(?,?,?,?)",
                (pid, "extractor", "proposed", json.dumps({"fields": list(extraction.facts)})),
            )
            return self.decode(c.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone())

    def edit(self, pid: str, version: int, facts: dict, actor: str):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            p = self.decode(c.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone())
            if p["status"] != "pending" or p["version"] != version:
                raise Conflict("Proposal changed or was already reviewed")
            c.execute("UPDATE proposals SET facts=?,version=version+1 WHERE id=?", (json.dumps(facts), pid))
            c.execute(
                "INSERT INTO audit(proposal_id,actor,action,detail) VALUES(?,?,?,?)",
                (pid, actor, "edited", json.dumps({"fields": list(facts)})),
            )
        return self.proposal(pid)

    def review(self, pid: str, version: int, decision: str, actor: str):
        if decision not in {"approve", "reject"}:
            raise ValueError("Unknown review decision")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            p = self.decode(c.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone())
            desired = "approved" if decision == "approve" else "rejected"
            if p["status"] == desired and p["version"] == version:
                return p
            if p["status"] != "pending" or p["version"] != version:
                raise Conflict("Proposal changed or was already reviewed")
            deal = self.decode(c.execute("SELECT * FROM deals WHERE id=?", (p["deal_id"],)).fetchone())
            if decision == "approve":
                if deal["revision"] != p["base_revision"]:
                    raise Conflict("Deal changed since extraction; regenerate against the latest revision")
                if not p["facts"]:
                    raise Conflict("No evidence-backed fields to approve")
                updates = {k: v["value"] for k, v in p["facts"].items()}
                merged = {**deal["fields"], **updates}
                c.execute(
                    "UPDATE deals SET fields=?,revision=revision+1 WHERE id=?",
                    (json.dumps(merged), p["deal_id"]),
                )
                # A durable intent is separate from remote delivery. Approval is never inferred from model text.
                payload = {
                    "deal_id": p["deal_id"],
                    "properties": updates,
                    "proposal_id": pid,
                    "version": version,
                }
                c.execute(
                    "INSERT OR IGNORE INTO outbox(key,payload) VALUES(?,?)",
                    (f"proposal:{pid}:v{version}", json.dumps(payload)),
                )
            c.execute("UPDATE proposals SET status=? WHERE id=?", (desired, pid))
            c.execute(
                "INSERT INTO audit(proposal_id,actor,action,detail) VALUES(?,?,?,?)",
                (pid, actor, desired, json.dumps({"version": version})),
            )
        return self.proposal(pid)

    def upsert_company(self, domain: str, payload: dict):
        with self.connect() as c:
            c.execute(
                "INSERT INTO companies VALUES(?,?) ON CONFLICT(domain) DO UPDATE SET payload=excluded.payload",
                (domain, json.dumps(payload)),
            )

    def task(self, account_id: str, kind: str):
        key = f"{account_id}:{kind}"
        with self.connect() as c:
            c.execute(
                "INSERT OR IGNORE INTO tasks(key,account_id,kind) VALUES(?,?,?)", (key, account_id, kind)
            )
            payload = {"account_id": account_id, "kind": kind, "entity": "health_task"}
            c.execute(
                "INSERT OR IGNORE INTO outbox(key,payload) VALUES(?,?)", ("task:" + key, json.dumps(payload))
            )
        return key

    def events(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]
