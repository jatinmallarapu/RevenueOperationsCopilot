"""Exercise write boundaries, stale snapshots and duplicate events, not only happy-path schemas."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from gtm_copilot.api import create_app
from gtm_copilot.models import Fact
from gtm_copilot.service import edit, propose
from gtm_copilot.store import Conflict, Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "crm.sqlite")
    with s.connect() as c:
        c.execute("INSERT INTO deals(id,account_id,name,amount) VALUES('deal_01','acct_01','Test deal',100)")
    return s


def test_proposals_are_not_writes(store):
    p = propose(store, "deal_01", "Main pain is duplicated review. Contact ae@example.com.")
    assert not store.deals()[0]["fields"]
    assert "ae@example.com" not in p["notes"]
    assert p["facts"]["pain"]["value"] == "duplicated review"


def test_repeated_extraction_and_approval_are_idempotent(store):
    p = propose(store, "deal_01", "Main pain is duplicated review.")
    assert propose(store, "deal_01", p["notes"])["id"] == p["id"]
    store.review(p["id"], 1, "approve", "operator")
    store.review(p["id"], 1, "approve", "operator")
    assert store.deals()[0]["revision"] == 1
    with store.connect() as c:
        assert c.execute("SELECT count(*) FROM outbox").fetchone()[0] == 1
    unchanged = propose(store, "deal_01", p["notes"])
    assert not unchanged["facts"]
    with pytest.raises(Conflict, match="No evidence"):
        store.review(unchanged["id"], 1, "approve", "operator")
    assert store.deals()[0]["revision"] == 1


def test_concurrent_approval_one_write(store):
    p = propose(store, "deal_01", "Main pain is duplicated review.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: store.review(p["id"], 1, "approve", "operator"), range(4)))
    assert all(p["status"] == "approved" for p in results)
    assert store.deals()[0]["revision"] == 1


def test_stale_deal_and_stale_edit_are_blocked(store):
    a = propose(store, "deal_01", "Main pain is duplicated review.")
    b = propose(store, "deal_01", "Main pain is missing audit trails.")
    store.review(a["id"], 1, "approve", "operator")
    with pytest.raises(Conflict, match="Deal changed"):
        store.review(b["id"], 1, "approve", "operator")
    edit(store, b["id"], 1, {}, "operator")
    with pytest.raises(Conflict):
        store.review(b["id"], 1, "approve", "operator")


def test_reject_does_not_change_deal(store):
    p = propose(store, "deal_01", "Main pain is duplicated review.")
    store.review(p["id"], 1, "reject", "operator")
    assert store.deals()[0]["fields"] == {}


def test_edited_unsupported_fact_is_rejected(store):
    p = propose(store, "deal_01", "Main pain is duplicated review.")
    with pytest.raises(ValueError):
        edit(
            store,
            p["id"],
            1,
            {"economic_buyer": Fact(value="CEO", quote="Main pain is duplicated review.")},
            "operator",
        )


def test_api_auth_csrf_contract_and_flow(store):
    app = create_app(store)
    with TestClient(app) as c:
        payload = {"deal_id": "deal_01", "notes": "Main pain is duplicated review."}
        assert c.post("/api/proposals", json=payload).status_code == 401
        h = {"x-operator-token": app.state.token}
        assert (
            c.post(
                "/api/proposals", json=payload, headers={**h, "origin": "https://evil.example"}
            ).status_code
            == 403
        )
        assert c.post("/api/proposals", json={**payload, "notes": ""}, headers=h).status_code == 422
        p = c.post("/api/proposals", json=payload, headers=h).json()
        assert (
            c.post(
                f"/api/proposals/{p['id']}/review", json={"version": 1, "decision": "approve"}, headers=h
            ).status_code
            == 200
        )
        assert (
            c.post(
                "/api/proposals/unknown/review", json={"version": 1, "decision": "approve"}, headers=h
            ).status_code
            == 404
        )
        assert c.get("/health").json()["external_writes"] is False
        assert "text/html" in c.get("/").headers["content-type"]
