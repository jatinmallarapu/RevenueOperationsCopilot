"""Prepare schema and optionally seed a named test portal; never run during default setup or CI."""

import argparse

import httpx

from gtm_copilot.connectors.hubspot import HubSpot
from gtm_copilot.models import FIELDS


def ensure_property(h, kind, name, label, unique=False):
    try:
        existing = h.request("GET", f"/crm/v3/properties/{kind}/{name}", safe=True)
        if unique and not existing.get("hasUniqueValue"):
            raise ValueError(f"{name} exists without uniqueness; fix the test portal schema")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 404:
            raise
        h.request(
            "POST",
            f"/crm/v3/properties/{kind}",
            payload={
                "name": name,
                "label": label,
                "type": "string",
                "fieldType": "text",
                "groupName": "companyinformation" if kind == "companies" else "dealinformation",
                "hasUniqueValue": unique,
            },
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--create-schema", action="store_true")
    args = p.parse_args()
    if not args.create_schema:
        p.error("Use --create-schema only after configuring a developer test portal")
    h = HubSpot()
    h.verify_test_portal()
    for name, label, unique in (
        ("parcel_domain", "Parcel normalized domain", True),
        ("parcel_icp_score", "Parcel ICP score", False),
        ("parcel_icp_reasoning", "Parcel ICP evidence", False),
    ):
        ensure_property(h, "companies", name, label, unique)
    for field in FIELDS:
        ensure_property(h, "deals", "parcel_" + field, "Parcel " + field.replace("_", " ").title())
    print("Test-portal schema prepared. Default local demo has not been uploaded.")


if __name__ == "__main__":
    main()
