"""Seed fictional accounts and 40 deals without resetting an operator's prior approvals."""

import csv
import json

from gtm_copilot.config import ROOT
from gtm_copilot.research.agent import research


def seed(store):
    accounts = list(csv.DictReader((ROOT / "data/demo/accounts.csv").open(encoding="utf-8")))
    with store.connect() as c:
        for i in range(40):
            a = accounts[i % len(accounts)]
            initial = {"pain": "manual document review"} if i % 3 == 0 else {}
            c.execute(
                "INSERT OR IGNORE INTO deals(id,account_id,name,amount,fields) VALUES(?,?,?,?,?)",
                (
                    f"deal_{i + 1:02d}",
                    a["account_id"],
                    a["name"] + " — pilot",
                    18000 + i * 500,
                    json.dumps(initial),
                ),
            )
    for line in (ROOT / "evals/datasets/accounts.jsonl").read_text(encoding="utf-8").splitlines():
        account = json.loads(line)
        research(account, account["pages"], store)
