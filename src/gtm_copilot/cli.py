"""Small commands expose each stage without hiding setup in a notebook."""

import argparse
import json

from gtm_copilot.config import runtime
from gtm_copilot.seed import seed
from gtm_copilot.service import propose
from gtm_copilot.store import Store


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["seed", "warehouse", "sync", "demo", "serve", "slack", "research"]
    )
    parser.add_argument("--url")
    parser.add_argument("--name", default="Public research account")
    parser.add_argument("--provider", choices=["rules", "openai", "ollama"], default="rules")
    args = parser.parse_args()
    root = runtime()
    store = Store(root / "crm.sqlite")
    if args.command == "seed":
        seed(store)
        print("Seeded 20 fictional companies and 40 deals; no external writes.")
    elif args.command == "warehouse":
        from gtm_copilot.warehouse.build import build

        print(json.dumps(build(root), default=str, indent=2))
    elif args.command == "sync":
        from gtm_copilot.warehouse.build import build

        for row in build(root):
            if row["health_flag"] in {"churn_risk", "expansion", "renewal_overdue"}:
                store.task(row["account_id"], row["health_flag"])
        print("Health tasks staged locally; repeat sync does not duplicate them.")
    elif args.command == "demo":
        from gtm_copilot.config import ROOT

        seed(store)
        notes = json.loads((ROOT / "data/demo/notes.json").read_text(encoding="utf-8"))[0]
        p = propose(store, notes["deal_id"], notes["notes"])
        print(
            json.dumps(
                {
                    "proposal_id": p["id"],
                    "status": p["status"],
                    "fields": list(p["facts"]),
                    "next": "parcel serve → review the evidence before approval",
                },
                indent=2,
            )
        )
    elif args.command == "serve":
        import uvicorn

        uvicorn.run("gtm_copilot.api:app", host="127.0.0.1", port=8090)
    elif args.command == "slack":
        from gtm_copilot.slack_bot.app import run

        run()
    elif args.command == "research":
        from urllib.parse import urlparse

        from gtm_copilot.connectors.web import Web
        from gtm_copilot.research.agent import research

        if not args.url:
            parser.error("--url required")
        host = urlparse(args.url).hostname
        if not host:
            parser.error("valid URL required")
        text = Web(root / "web-cache", [host]).fetch(args.url)
        print(
            json.dumps(
                research(
                    {"domain": host, "name": args.name, "source_mode": "public"},
                    [{"url": args.url, "text": text}],
                    store,
                    args.provider,
                ),
                indent=2,
            )
        )
