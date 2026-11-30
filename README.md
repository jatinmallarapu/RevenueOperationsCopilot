# Parcel · Revenue Operations Copilot

**A revenue team's workbench for cited account research, evidence-backed CRM updates, and a trusted customer-health view—with a human approving every notes-to-CRM change.**

[![quality](https://github.com/jatinmallarapu/RevenueOperationsCopilot/actions/workflows/ci.yml/badge.svg)](https://github.com/jatinmallarapu/RevenueOperationsCopilot/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-356847)
![MIT](https://img.shields.io/badge/license-MIT-356847)

![Parcel review workbench](assets/workbench.png)

[Watch the workflow](assets/demo.gif) · [Architecture](docs/architecture.md) · [Build vs buy](docs/build-vs-buy.md) · [Operating standards](docs/standards.md) · [Failure analysis](docs/failure-analysis.md)

## The problem

Salespeople copy rough call notes into inconsistent CRM fields. Customer-success teams discover declining usage too late. Revenue leaders see several disconnected versions of the customer—and cannot tell whether an automation actually helped.

Parcel Legal is a **fictional** legal-workflow SaaS company. Its copilot connects those jobs without letting a model silently change the system of record.

## Four connected workflows

| Job | What works in v0.1 |
|---|---|
| Find customers | LangGraph stages collect page evidence, extract ICP signals, expose scoring arithmetic, and deduplicate local companies by domain. Optional model judgement is bounded to ±20 and requires valid citations. |
| Win customers | Rules/OpenAI/Ollama extraction proposes MEDDICC, next-step and close-date fields. Exact quotes, editable revisions, approval/rejection, optimistic concurrency and an audit trail protect the update. |
| Grow customers | Actual dbt models on DuckDB join account IDs, weekly usage and monthly billing, flag renewal-related usage declines and seat saturation, and stage deduplicated CSM tasks. |
| Prove impact | The workbench shows evidence, coverage, health and measured software quality. Time saved and pipeline impact remain unclaimed until a human pilot. Slack Socket Mode handlers and HubSpot test-portal delivery adapters are included. |

## Results and claim boundaries

The default run uses a **deterministic rules baseline**, not an LLM pretending to be successful. Evaluation executes 40 synthetic notes (30 supported-pattern cases, 10 challenge cases) and 20 synthetic research accounts. The compositional data is **not independently human-verified**. Full predictions and mistakes are retained under [evals/results](evals/results).

<!-- MEASURED_RESULTS -->
| Software measure | Measured result | Scope |
|---|---:|---|
| Field precision | 100% (217/217 emitted fields) | Exact-match synthetic labels |
| Overall field recall | 97.31% (217/223) | Dominated by 30 supported-pattern cases |
| **Challenge-field recall** | **14.29% (1/7)** | Ten challenge cases; baseline misses indirect phrasing |
| Unsupported-field rate | 0% (0/217) | Not a live-model hallucination estimate |
| Evidence quote validity | 100% | Exact substring checks |
| Research signal-set accuracy / citation validity | 100% / 100% | 20 synthetic account pages only |
| Model calls / API spend | 0 / $0 | Rule-mode software evaluation; compute cost excluded |

The low challenge recall matters more than the high aggregate score for unfamiliar phrasing. Live-model performance remains unmeasured. The [40 per-case predictions](evals/results/predictions.jsonl) expose all six missed fields. Source and dataset hashes accompany the report; `python scripts/verify_results.py` checks them.
<!-- END_MEASURED_RESULTS -->

| Business outcome | Current evidence |
|---|---|
| Human minutes saved | Not measured; [paired study protocol](docs/impact-report.md) included |
| Pipeline or revenue created | Not measured; all demo deals and amounts are synthetic |
| Cheap vs frontier model | Adapter and eval commands ready; live comparison not run |
| HubSpot / Slack live round trip | Requires configured developer test accounts; mocked contracts alone are not a live trial |

## Architecture

```mermaid
flowchart LR
  Web[Public pages / labeled demo pages] --> Research[LangGraph research + explainable ICP]
  Research --> CRM[Local CRM / test HubSpot adapter]
  Notes[Rough call notes] --> Extract[Rules / OpenAI / Ollama]
  Extract --> Guard[Exact evidence guard]
  Guard --> Review[Human: dashboard or Slack]
  Review --> Tx[Atomic deal + audit + outbox]
  Tx --> CRM
  CRM --> Warehouse[DuckDB + dbt]
  Usage[Synthetic product usage] --> Warehouse
  Billing[Synthetic billing / Stripe test reader] --> Warehouse
  Warehouse --> Health[Customer health + staged CSM tasks]
  Health --> UI[Revenue workbench + account brief]
```

## Why these choices

- **Evidence before confidence:** unsupported fields are dropped. Exact quote containment is testable; it does not prove semantic truth, so a person still approves.
- **A durable approval boundary:** concurrent duplicate clicks commit once. Edited proposals require their latest version. A stale deal snapshot fails instead of overwriting newer work.
- **Idempotency with limits:** company upserts use a unique key. Uncertain note/task creates stop for reconciliation; we do not claim a network timeout can be made magically exactly-once.
- **A small warehouse:** SQL makes definitions reviewable. Missing weekly observations produce `insufficient_data`, not a falsely reassuring trend.
- **Build only the workflow gap:** buy enrichment when coverage justifies it; build the organization-specific review layer. The [decision memo](docs/build-vs-buy.md) includes cost bases and an explicitly hypothetical break-even worksheet.

## Run locally

Use Python 3.12 and Node 22 for optional browser verification. Activate a virtual environment first.

```sh
git clone https://github.com/jatinmallarapu/RevenueOperationsCopilot.git
cd RevenueOperationsCopilot
make setup && make demo
make run
```

Open [localhost:8090](http://127.0.0.1:8090). Load a sample, extract a proposal, inspect the quotes, edit if necessary, then approve or reject. `make demo` runs the real dbt models and stages a pending proposal; it never approves for you. No API key is required.

On Windows without Make:

```powershell
python -m pip install -c requirements.lock -e ".[dev]"
parcel seed
parcel warehouse
parcel demo
parcel serve
```

Or run `docker compose up --build`. The container listens only on the host's loopback address. No credentials are mounted by default.

## Reproduce the checks

```sh
make lint types test eval
make sync                      # repeatable local CSM task staging
python scripts/check_warehouse.py
python scripts/secret_scan.py
npm ci && npx playwright install chromium
# With parcel serve running in another terminal:
npm run test:browser
```

CI runs the extractor on the frozen cases, checks a three-percentage-point recall regression limit and a 2% unsupported-field ceiling, executes dbt data tests, exercises review/edit/approval in Chromium at three widths, and starts the Docker stack. Browser tests check serious/critical axe findings; passing them is not an accessibility certification.

## Integrations and public research

Read [test-account setup](docs/integrations.md). `.env.example` lists the variables. Live writes require an explicit test-portal opt-in, a matching portal ID and a manually selected remote object ID. Local approval stages an outbox intent; it does not secretly send a Slack message or change HubSpot.

`data/public_accounts.csv` contains 20 public firm/domain **seeds**, not verified prospect research or endorsed ICP scores. Demo scores belong only to fictional `.example` accounts. To research an actual allowed public page, respecting its robots policy:

```sh
parcel research --name "A firm" --url https://www.example.org/practice
# Add --provider ollama or --provider openai only when deliberately configured.
```

Public research is staged locally and never sends outreach. Raw fetched pages stay in ignored runtime storage. No real customer data, recordings or contact lists are committed.

## Data and security

All seeded sales conversations, usage and billing are synthetic and labeled. No model weights or secrets are included. Regex masking covers email addresses and long numeric identifiers, while preserving ISO close dates; it is not full PII anonymization. The app is a single-operator loopback workbench. Production needs SSO, authorization, retention controls, encrypted storage, remote revision checks and an egress-restricted fetch service. See [standards](docs/standards.md).

## Next evidence to collect

1. Connect a developer test portal and test Slack workspace; capture a successful live acceptance trace.
2. Run identical frozen cases on two explicitly configured models, including token counts, cost basis and correction rates.
3. Obtain independent natural-language labels and add contradiction, speaker-attribution and relative-date cases.
4. Run the paired 2–5-person timing study before claiming hours saved, adoption or ROI.

Independent personal project. Not affiliated with Orbital, HubSpot, Slack, Stripe or any named law firm. MIT licensed.
