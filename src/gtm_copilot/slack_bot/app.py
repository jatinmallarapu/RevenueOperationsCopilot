"""Socket Mode routes signed Slack interactions through the same versioned review service."""

import json
import os

from gtm_copilot.models import Fact
from gtm_copilot.service import edit


def blocks(proposal):
    token = json.dumps({"id": proposal["id"], "version": proposal["version"]})
    facts = "\n".join(
        f"• {k.replace('_', ' ').title()}: {v['value']}\n  Evidence: {v['quote']}"
        for k, v in proposal["facts"].items()
    )
    return [
        {
            "type": "section",
            "text": {
                "type": "plain_text",
                "text": f"Review {proposal['deal_id']} · v{proposal['version']}\n{facts}"[:2900],
            },
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": label},
                    "action_id": action,
                    "value": token,
                }
                for label, action in (
                    ("Approve", "parcel_approve"),
                    ("Edit", "parcel_edit"),
                    ("Reject", "parcel_reject"),
                )
            ],
        },
    ]


def run():
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    from gtm_copilot.config import runtime
    from gtm_copilot.store import Store
    from gtm_copilot.warehouse.build import health

    allowed = set(filter(None, os.getenv("SLACK_APPROVER_IDS", "").split(",")))
    if not allowed:
        raise ValueError("Configure explicit SLACK_APPROVER_IDS before enabling review")
    app = App(token=os.environ["SLACK_BOT_TOKEN"], signing_secret=os.environ["SLACK_SIGNING_SECRET"])
    store = Store(runtime() / "crm.sqlite")

    @app.command("/account")
    def account(ack, command, respond):
        ack()
        if command["user_id"] not in allowed:
            respond("This account brief is restricted to configured reviewers.")
            return
        query = command.get("text", "").strip().casefold()
        rows = [r for r in health(runtime()) if query and query in r["name"].casefold()]
        if len(rows) != 1:
            respond("Use a more specific account name; expected one matching account.")
            return
        r = rows[0]
        deals = [d for d in store.deals() if d["account_id"] == r["account_id"]]
        with store.connect() as c:
            company = c.execute("SELECT payload FROM companies WHERE domain=?", (r["domain"],)).fetchone()
            last_touch = c.execute(
                "SELECT max(a.created_at) FROM audit a JOIN proposals p ON p.id=a.proposal_id JOIN deals d ON d.id=p.deal_id WHERE d.account_id=?",
                (r["account_id"],),
            ).fetchone()[0]
        fit = json.loads(company["payload"])["score"] if company else "not researched"
        respond(
            {
                "response_type": "ephemeral",
                "text": f"{r['name']} · fit {fit}/100 · {r['health_flag']} · MRR ${r['mrr']:,.0f} · {len(deals)} synthetic open deals · last local activity {last_touch or 'none'}. Demo data; no real pipeline impact.",
            }
        )

    @app.command("/parcel-review")
    def queue(ack, command, respond, client):
        ack()
        if command["user_id"] not in allowed:
            respond("Not authorized")
            return
        pending = [p for p in store.proposals() if p["status"] == "pending"]
        for p in pending[:5]:
            client.chat_postMessage(
                channel=os.environ["SLACK_REVIEW_CHANNEL"], text="Parcel review request", blocks=blocks(p)
            )
        respond(f"Posted {min(5, len(pending))} review requests.")

    @app.action("parcel_approve")
    @app.action("parcel_reject")
    @app.action("parcel_edit")
    def review(ack, body, client, respond):
        ack()  # Acknowledge before database or modal work to meet Slack's 3-second deadline.
        actor = body["user"]["id"]
        if actor not in allowed:
            respond("Not authorized")
            return
        action = body["actions"][0]
        token = json.loads(action["value"])
        try:
            if action["action_id"] == "parcel_edit":
                p = store.proposal(token["id"])
                client.views_open(
                    trigger_id=body["trigger_id"],
                    view={
                        "type": "modal",
                        "callback_id": "parcel_edit_submit",
                        "private_metadata": json.dumps(token),
                        "title": {"type": "plain_text", "text": "Edit evidence"},
                        "submit": {"type": "plain_text", "text": "Save revision"},
                        "blocks": [
                            {
                                "type": "input",
                                "block_id": "facts",
                                "label": {"type": "plain_text", "text": "Facts JSON: value and exact quote"},
                                "element": {
                                    "type": "plain_text_input",
                                    "action_id": "json",
                                    "multiline": True,
                                    "initial_value": json.dumps(p["facts"], indent=2),
                                },
                            }
                        ],
                    },
                )
            else:
                p = store.review(
                    token["id"],
                    token["version"],
                    "approve" if action["action_id"] == "parcel_approve" else "reject",
                    f"slack:{actor}",
                )
                client.chat_update(
                    channel=body["channel"]["id"],
                    ts=body["message"]["ts"],
                    text=f"Proposal {p['status']} by reviewer",
                    blocks=[],
                )
        except (ValueError, KeyError):
            respond("Proposal changed or is invalid. Refresh the review queue.")

    @app.view("parcel_edit_submit")
    def submit(ack, body, view):
        actor = body["user"]["id"]
        if actor not in allowed:
            ack(response_action="errors", errors={"facts": "Not authorized"})
            return
        try:
            token = json.loads(view["private_metadata"])
            raw = json.loads(view["state"]["values"]["facts"]["json"]["value"])
            facts = {k: Fact.model_validate(v) for k, v in raw.items()}
            edit(store, token["id"], token["version"], facts, f"slack:{actor}")
        except (ValueError, KeyError, AttributeError):
            ack(
                response_action="errors",
                errors={"facts": "Invalid evidence or stale revision. Reopen the proposal."},
            )
            return
        ack()

    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()
