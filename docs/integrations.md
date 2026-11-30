# Connect a test workspace

No integrations were connected during the build. Contract tests use `httpx.MockTransport`. These instructions create a separate live acceptance test, not evidence that it already passed.

## HubSpot developer test portal

Create your own developer test account using [HubSpot's current developer documentation](https://developers.hubspot.com/). A free production CRM portal is not the same thing as a developer test portal. Obtain a private-app token with the minimum company, deal, note and task scopes needed for your chosen commands. Store it only in `.env`. Do not request contact access if you do not use contacts.

Set `HUBSPOT_TEST_PORTAL_ID` to that test account, `HUBSPOT_ALLOW_TEST_WRITES=1`, and `HUBSPOT_TOKEN`. The adapter verifies token portal ID using `/integrations/v1/me`. This confirms identity, not whether HubSpot classifies the portal as a developer test account: the operator must select one correctly.

```sh
python scripts/seed_hubspot.py --create-schema
python scripts/export_hubspot.py
# After local human approval and manual mapping to an existing test deal:
python scripts/deliver_hubspot.py --proposal PROPOSAL_ID --remote-deal-id TEST_DEAL_ID
```

Company upserts require the custom unique `parcel_domain` property. The [HubSpot batch upsert API](https://developers.hubspot.com/docs/api-reference/legacy/crm/objects/objects/batch/upsert-objects) receives `idProperty` per input. This prevents a concurrent search/create race. This project does not create forty remote deals automatically: its default seed creates forty **local** fake deals, and the operator chooses a remote test deal before delivery.

Notes include the durable proposal marker and are associated with the mapped deal. If delivery stops in `sending` or `needs_reconciliation`, inspect the remote record and its note marker. If a note already exists, record the remote ID in the ledger; if the deal has changed, resolve the diff before attempting delivery. Do not reset uncertain rows blindly. A ledger administration UI and remote revision compare are future production requirements.

## Slack

Create a test Slack app using `slack-manifest.yaml`, enable Socket Mode, and install it in your own test workspace. Use an app-level token with `connections:write` and bot scopes `commands`, `chat:write`. The [Bolt Socket Mode guide](https://docs.slack.dev/tools/bolt-python/concepts/socket-mode) describes the authenticated WebSocket transport. No public callback server is required.

Set `SLACK_APP_TOKEN`, `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET`, `SLACK_APPROVER_IDS` (comma-separated user IDs), and `SLACK_REVIEW_CHANNEL`. Run `parcel slack`. `/account Alder` returns a local customer-health brief. `/parcel-review` explicitly posts up to five pending review cards; Approve/Edit/Reject use the same SQLite checks as the dashboard. Edited cards must be reposted from the queue; old buttons fail on version mismatch. Bolt handlers [acknowledge actions](https://docs.slack.dev/tools/bolt-python/concepts/actions) before review work.

## Models and Stripe

The default `rules` provider performs no model calls. For a local model, configure an OpenAI-compatible Ollama endpoint, select Ollama in the UI, and run `python -m evals.run_evals --provider ollama`. For OpenAI, configure a key in `.env`, set the model explicitly and set an account budget before running. Preserve the results directory before comparing providers: the CLI writes to `evals/results` by default.

`connectors/stripe_test.py` is a bounded, read-only test-invoice adapter. It rejects live keys and live-mode objects. It does not convert arbitrary invoices into MRR. Demo billing CSVs are the default, so no Stripe account is required.
