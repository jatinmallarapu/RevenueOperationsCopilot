"""Recompute headline counts from retained predictions and check their input/source fingerprints."""

import hashlib
import json

from gtm_copilot.config import ROOT


def metrics(rows):
    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    emitted = tp + fp
    return {
        "precision": tp / emitted if emitted else 1,
        "recall": tp / (tp + fn) if tp + fn else 1,
        "hallucination_rate": fp / emitted if emitted else 0,
        "evidence_validity": sum(r["valid_quotes"] for r in rows) / emitted if emitted else 1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


report = json.loads((ROOT / "evals/results/report.json").read_text(encoding="utf-8"))
rows = [
    json.loads(line)
    for line in (ROOT / "evals/results/predictions.jsonl").read_text(encoding="utf-8").splitlines()
]
cases = {
    r["id"]: r
    for r in map(json.loads, (ROOT / "evals/datasets/notes.jsonl").read_text(encoding="utf-8").splitlines())
}
assert len(rows) == len(cases) == report["cases"] == 40
assert len({r["id"] for r in rows}) == 40
for r in rows:
    gold = cases[r["id"]]["gold"]
    assert r["gold"] == gold
    tp = sum(gold.get(k) == v for k, v in r["predicted"].items())
    assert (r["tp"], r["fp"], r["fn"]) == (tp, len(r["predicted"]) - tp, len(gold) - tp)
assert metrics(rows) == report["overall"]
assert (
    hashlib.sha256((ROOT / "evals/datasets/notes.jsonl").read_text(encoding="utf-8").encode()).hexdigest()
    == report["dataset_sha256"]
)
assert (
    hashlib.sha256((ROOT / "evals/datasets/accounts.jsonl").read_text(encoding="utf-8").encode()).hexdigest()
    == report["accounts_sha256"]
)
for name, digest in report["code_sha256"].items():
    assert (
        hashlib.sha256((ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()
        == digest
    ), name
print("40 retained predictions, aggregate metrics, datasets and source fingerprints verified.")
