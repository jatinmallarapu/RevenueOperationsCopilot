"""Export only selected test-portal properties; identity mapping stays an explicit operator step."""

import json

from gtm_copilot.config import runtime
from gtm_copilot.connectors.hubspot import HubSpot

if __name__ == "__main__":
    h = HubSpot()
    h.verify_test_portal()
    dest = runtime() / "hubspot-export.json"
    rows = {
        "companies": h.list_objects("companies", ["name", "domain", "parcel_domain"]),
        "deals": h.list_objects("deals", ["dealname", "amount", "dealstage"]),
    }
    dest.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(
        "Saved selected test-portal properties under ignored runtime storage; map IDs before warehouse import."
    )
