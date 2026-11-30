# From a conversation to a reviewable change

```mermaid
flowchart LR
  W[Allowlisted public pages] --> R[LangGraph research stages]
  R --> C[Local company cache / optional test-portal upsert]
  N[Untrusted call notes] --> P[Rules / OpenAI / Ollama]
  P --> E[Evidence guard]
  E --> Q[Versioned proposal]
  Q --> H[Dashboard or Slack reviewer]
  H --> T[SQLite transaction: deal + audit + outbox]
  T --> D[Explicit HubSpot test-portal delivery]
  CRM[CRM export] --> DB[DuckDB raw tables]
  U[Synthetic product events] --> DB
  B[Synthetic monthly billing / optional Stripe test read] --> DB
  DB --> SQL[dbt models + tests]
  SQL --> UI[Customer health + impact workbench]
```

The default run needs no credentials. It uses a real SQLite database, actual LangGraph research stages, actual DuckDB/dbt SQL, and HTTP endpoints. The extraction baseline is deterministic sentence matching. It is explicitly not a trained model or a simulated frontier LLM.

SQLite `BEGIN IMMEDIATE` serializes competing approvals. Proposals retain the deal revision at extraction time; edits increment the proposal version. An approval commits the field diff, audit event, and delivery intent atomically. Two reviewers clicking the same version yield one deal revision and one outbox intent. A competing proposal becomes stale rather than silently overwriting approved data.

HubSpot has no cross-object transaction spanning a deal and a note. An uncertain note create moves the intent to `needs_reconciliation`; an operator must find the note using its change marker before resetting anything. No exactly-once guarantee is claimed across network partitions. Company deduplication uses an explicitly created unique `parcel_domain` property, not eventually indexed search-then-create.

The web fetcher rejects private DNS addresses, non-HTTPS, redirects, unconfigured hosts and large pages. This is a local research utility, not a hardened multi-tenant fetch proxy: DNS rebinding remains a reason to put live fetching behind an egress allowlist in production.

## Warehouse semantics

`dim_account` joins on stable account ID; names are display attributes. `fct_usage_weekly` preserves a zero as an observation. Health requires four recent and eight prior observations, checks overdue renewals, and uses a fixed as-of date. `fct_mrr` sums paid USD monthly recurring rows only. Real invoice proration, credit notes, annual contracts, FX and slowly changing dimensions require additional modeling.

The optional Stripe reader and HubSpot export script collect bounded raw data. They do not guess cross-system identity: an operator must map CRM IDs and Stripe customer IDs to `account_id` before replacing the demo inputs. Automatic live warehouse ingestion is deliberately not claimed.
