"""Deliver one explicitly mapped customer-success task to a developer test portal."""

import argparse

from gtm_copilot.config import runtime
from gtm_copilot.connectors.hubspot import HubSpot
from gtm_copilot.store import Store

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--account-id", required=True)
    p.add_argument("--kind", required=True, choices=["churn_risk", "expansion", "renewal_overdue"])
    p.add_argument("--remote-company-id", required=True, type=int)
    args = p.parse_args()
    key = f"task:{args.account_id}:{args.kind}"
    print(HubSpot().deliver_task(Store(runtime() / "crm.sqlite"), key, args.remote_company_id))
