"""Test-portal adapter: bounded reads and replay-safe updates; ambiguous creates stop for reconciliation."""

import os
import time

import httpx


class AmbiguousWrite(RuntimeError):
    """The server may have committed; do not blindly repeat a create."""


class HubSpot:
    def __init__(self, token=None, transport=None, sleep=time.sleep):
        self.c = httpx.Client(
            base_url="https://api.hubapi.com",
            headers={"Authorization": f"Bearer {token or os.getenv('HUBSPOT_TOKEN', '')}"},
            timeout=20,
            transport=transport,
        )
        self.sleep = sleep

    def request(self, method, path, *, payload=None, safe=False):
        for attempt in range(4):
            try:
                r = self.c.request(method, path, json=payload)
            except httpx.TransportError as exc:
                if not safe:
                    raise AmbiguousWrite("Network failed after a potentially committed write") from exc
                if attempt == 3:
                    raise
                self.sleep(2**attempt)
                continue
            if r.status_code == 429 or (safe and r.status_code >= 500):
                if attempt < 3:
                    try:
                        wait = min(30, max(0, float(r.headers.get("Retry-After", 2**attempt))))
                    except ValueError:
                        wait = 2**attempt
                    self.sleep(wait)
                    continue
            if not safe and r.status_code >= 500:
                raise AmbiguousWrite("Server error after write; reconcile remote state before retrying")
            r.raise_for_status()
            return r.json() if r.content else {}
        raise RuntimeError("retry limit")

    def verify_test_portal(self):
        if os.getenv("HUBSPOT_ALLOW_TEST_WRITES") != "1" or not os.getenv("HUBSPOT_TEST_PORTAL_ID"):
            raise PermissionError("Explicit test-portal write configuration required")
        info = self.request("GET", "/integrations/v1/me", safe=True)
        if str(info["portalId"]) != os.environ["HUBSPOT_TEST_PORTAL_ID"]:
            raise PermissionError("Token does not belong to configured test portal")

    def upsert_company(self, domain, props):
        self.verify_test_portal()
        # A custom unique property avoids search-index lag and concurrent search-then-create races.
        return self.request(
            "POST",
            "/crm/v3/objects/companies/batch/upsert",
            safe=True,
            payload={
                "inputs": [
                    {
                        "id": domain.lower().removeprefix("www."),
                        "idProperty": "parcel_domain",
                        "properties": props,
                    }
                ]
            },
        )

    def list_objects(self, kind, properties):
        if kind not in {"companies", "deals", "tasks", "notes"}:
            raise ValueError("unsupported CRM object")
        results, after = [], None
        for _ in range(100):
            path = f"/crm/v3/objects/{kind}?limit=100&properties={','.join(properties)}" + (
                f"&after={after}" if after else ""
            )
            page = self.request("GET", path, safe=True)
            results.extend(page["results"])
            after = page.get("paging", {}).get("next", {}).get("after")
            if not after:
                return results
        raise RuntimeError("pagination safety limit reached; narrow the sync")

    def deliver(self, store, key, remote_deal_id):
        self.verify_test_portal()
        with store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT * FROM outbox WHERE key=?", (key,)).fetchone()
            p = store.decode(row)
            if p["state"] == "delivered":
                return p
            if p["state"] != "pending":
                raise AmbiguousWrite("Delivery already claimed; reconcile before resetting it")
            c.execute("UPDATE outbox SET state='sending' WHERE key=?", (key,))
        try:
            import html

            props = {f"parcel_{k}": v for k, v in p["payload"]["properties"].items()}
            # PATCH setting the same values is replay-safe; note creation is not.
            self.request(
                "PATCH",
                f"/crm/v3/objects/deals/{int(remote_deal_id)}",
                payload={"properties": props},
                safe=True,
            )
            note = self.request(
                "POST",
                "/crm/v3/objects/notes",
                payload={
                    "properties": {
                        "hs_timestamp": str(int(time.time() * 1000)),
                        "hs_note_body": html.escape(f"Parcel approved change {key}: {props}"),
                    },
                    "associations": [
                        {
                            "to": {"id": str(remote_deal_id)},
                            "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 214}],
                        }
                    ],
                },
            )
        except Exception:
            with store.connect() as c:
                c.execute("UPDATE outbox SET state='needs_reconciliation' WHERE key=?", (key,))
            raise
        with store.connect() as c:
            c.execute("UPDATE outbox SET state='delivered',remote_id=? WHERE key=?", (note["id"], key))
        return {"state": "delivered", "remote_id": note["id"]}

    def deliver_task(self, store, key, remote_company_id):
        """Send one staged CSM task; explicit ID mapping avoids guessing a company by display name."""
        self.verify_test_portal()
        with store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            p = store.decode(c.execute("SELECT * FROM outbox WHERE key=?", (key,)).fetchone())
            if p["payload"].get("entity") != "health_task":
                raise ValueError("Not a staged health task")
            if p["state"] == "delivered":
                return p
            if p["state"] != "pending":
                raise AmbiguousWrite("Task delivery requires reconciliation")
            c.execute("UPDATE outbox SET state='sending' WHERE key=?", (key,))
        try:
            labels = self.request("GET", "/crm/v4/associations/tasks/companies/labels", safe=True)
            link = next(
                label
                for label in labels["results"]
                if label.get("label") is None and label["category"] == "HUBSPOT_DEFINED"
            )
            task = self.request(
                "POST",
                "/crm/v3/objects/tasks",
                payload={
                    "properties": {
                        "hs_timestamp": str(int(time.time() * 1000) + 172800000),
                        "hs_task_subject": f"Parcel {p['payload']['kind']}: {p['payload']['account_id']}",
                        "hs_task_status": "NOT_STARTED",
                        "hs_task_body": f"Review customer-health evidence. Change marker: {key}",
                    },
                    "associations": [
                        {
                            "to": {"id": str(int(remote_company_id))},
                            "types": [
                                {"associationCategory": link["category"], "associationTypeId": link["typeId"]}
                            ],
                        }
                    ],
                },
            )
        except Exception:
            with store.connect() as c:
                c.execute("UPDATE outbox SET state='needs_reconciliation' WHERE key=?", (key,))
            raise
        with store.connect() as c:
            c.execute("UPDATE outbox SET state='delivered',remote_id=? WHERE key=?", (task["id"], key))
        return {"state": "delivered", "remote_id": task["id"]}
