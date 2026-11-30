"""An optional read-only billing source that refuses live Stripe keys."""

import httpx


def invoices(key: str):
    if not key.startswith(("sk_test_", "rk_test_")):
        raise ValueError("Only Stripe test-mode keys are accepted")
    rows, after = [], None
    with httpx.Client(base_url="https://api.stripe.com/v1", auth=(key, ""), timeout=20) as client:
        for _ in range(100):
            response = client.get(
                "/invoices", params={"limit": 100, **({"starting_after": after} if after else {})}
            )
            response.raise_for_status()
            data = response.json()
            if any(item.get("livemode") for item in data["data"]):
                raise ValueError("Live billing data rejected")
            rows.extend(data["data"])
            if not data.get("has_more"):
                return rows
            after = data["data"][-1]["id"]
    raise RuntimeError("invoice pagination bound reached")
