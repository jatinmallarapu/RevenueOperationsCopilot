"""Contract mocks reproduce rate limits and ambiguous writes without sending any external data."""

import httpx
import pytest

from gtm_copilot.connectors.hubspot import AmbiguousWrite, HubSpot
from gtm_copilot.connectors.stripe_test import invoices
from gtm_copilot.connectors.web import validate_url


def test_read_retries_429_with_bounded_delay():
    calls = []

    def handler(req):
        calls.append(req)
        return (
            httpx.Response(429, headers={"Retry-After": "2"})
            if len(calls) == 1
            else httpx.Response(200, json={"results": []})
        )

    sleeps = []
    h = HubSpot("fake", httpx.MockTransport(handler), sleeps.append)
    assert h.request("GET", "/example", safe=True) == {"results": []}
    assert sleeps == [2]


def test_ambiguous_create_never_retries():
    calls = []

    def handler(req):
        calls.append(req)
        raise httpx.ReadTimeout("lost reply")

    h = HubSpot("fake", httpx.MockTransport(handler), lambda _: None)
    with pytest.raises(AmbiguousWrite):
        h.request("POST", "/crm/v3/objects/notes", payload={})
    assert len(calls) == 1


def test_live_stripe_and_unapproved_hubspot_are_blocked(monkeypatch):
    monkeypatch.delenv("HUBSPOT_ALLOW_TEST_WRITES", raising=False)
    with pytest.raises(PermissionError):
        HubSpot("fake").upsert_company("example.com", {})
    with pytest.raises(ValueError):
        invoices("sk_live_fake")


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://127.0.0.1",
        "https://example.com:8080",
        "https://evil.example",
        "https://user:pass@example.com",
    ],
)
def test_fetch_boundary(url):
    with pytest.raises(ValueError):
        validate_url(url, {"example.com"})


def test_slack_blocks_have_review_actions_without_mention_expansion():
    from gtm_copilot.slack_bot.app import blocks

    result = blocks(
        {
            "id": "abc",
            "version": 1,
            "deal_id": "demo",
            "facts": {"pain": {"value": "<@U123>", "quote": "<@U123>"}},
        }
    )
    assert result[0]["text"]["type"] == "plain_text"
    assert {b["action_id"] for b in result[1]["elements"]} == {
        "parcel_approve",
        "parcel_edit",
        "parcel_reject",
    }


def test_company_upsert_uses_unique_key_and_portal_check(monkeypatch):
    import json

    calls = []
    monkeypatch.setenv("HUBSPOT_ALLOW_TEST_WRITES", "1")
    monkeypatch.setenv("HUBSPOT_TEST_PORTAL_ID", "123")

    def handler(req):
        calls.append(req)
        return httpx.Response(
            200, json={"portalId": 123} if req.url.path.endswith("/me") else {"results": [{"id": "1"}]}
        )

    h = HubSpot("fake", httpx.MockTransport(handler), lambda _: None)
    h.upsert_company("www.alder.example", {"name": "Alder"})
    payload = json.loads(calls[-1].content)
    assert payload["inputs"][0]["idProperty"] == "parcel_domain"
    assert payload["inputs"][0]["id"] == "alder.example"


def test_partial_delivery_is_not_replayed(tmp_path, monkeypatch):
    from gtm_copilot.service import propose
    from gtm_copilot.store import Store

    monkeypatch.setenv("HUBSPOT_ALLOW_TEST_WRITES", "1")
    monkeypatch.setenv("HUBSPOT_TEST_PORTAL_ID", "123")
    s = Store(tmp_path / "crm.sqlite")
    with s.connect() as c:
        c.execute("INSERT INTO deals(id,account_id,name,amount) VALUES('deal_01','a','Demo',1)")
    p = propose(s, "deal_01", "Main pain is duplicated work.")
    s.review(p["id"], 1, "approve", "test")
    calls = []

    def handler(req):
        calls.append(req.url.path)
        if req.url.path.endswith("/me"):
            return httpx.Response(200, json={"portalId": 123})
        if req.method == "PATCH":
            return httpx.Response(200, json={"id": "999"})
        raise httpx.ReadTimeout("reply lost after note may have been created")

    h = HubSpot("fake", httpx.MockTransport(handler), lambda _: None)
    key = f"proposal:{p['id']}:v1"
    with pytest.raises(AmbiguousWrite):
        h.deliver(s, key, 999)
    with pytest.raises(AmbiguousWrite, match="reconcile"):
        h.deliver(s, key, 999)
    assert calls.count("/crm/v3/objects/notes") == 1
    with s.connect() as c:
        assert (
            c.execute("SELECT state FROM outbox WHERE key=?", (key,)).fetchone()[0] == "needs_reconciliation"
        )
