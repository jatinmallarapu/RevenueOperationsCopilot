"""An explicit command separates human approval from remote side effects."""

import argparse

from gtm_copilot.config import runtime
from gtm_copilot.connectors.hubspot import HubSpot
from gtm_copilot.store import Store

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--proposal", required=True)
    p.add_argument("--remote-deal-id", required=True, type=int)
    args = p.parse_args()
    store = Store(runtime() / "crm.sqlite")
    proposal = store.proposal(args.proposal)
    if proposal["status"] != "approved":
        p.error("Only an approved proposal can be delivered")
    print(HubSpot().deliver(store, f"proposal:{proposal['id']}:v{proposal['version']}", args.remote_deal_id))
