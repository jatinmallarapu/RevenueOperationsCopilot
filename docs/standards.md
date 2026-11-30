# Operating standards

## Before a CRM write

1. Remove routine email and long numeric identifiers before sending notes to a provider or persisting them. Names and contextual business PII can remain: this regex is data minimization, not anonymization or a DLP product.
2. Extract only the nine allowed fields. Each needs an exact source substring containing the proposed value. Empty fields stay empty; there is no destructive blanking.
3. A person reviews each diff. Edits must retain supporting evidence and increment the proposal version. A model's confidence never authorizes a write.
4. Compare the current deal revision before approval. Reject stale changes; regenerate and review again.
5. Commit local updates, audit metadata and outbox together. Deliver externally only through explicit test-portal configuration and an operator-chosen remote deal mapping.

Evidence containment is necessary, not sufficient: a quote can be contradictory, outdated, hypothetical or misattributed. Conservative negation filtering blocks common cases but cannot replace human review. This implementation does not claim semantic entailment or calibrated confidence.

## Retries and reconciliation

Reads, unique company upserts and same-value PATCH requests have at most four attempts. Retry 429 using a capped Retry-After and bounded exponential waits for safe transport/server errors. Ordinary 4xx responses fail immediately. Note/task creates are not retried after uncertain transport or server errors. An outbox row claimed by a crashed process requires reconciliation, never automatic re-sending.

Local tasks have a unique `(account, signal type)` key; rerunning sync cannot duplicate an open task. The v0.1 task lifecycle does not automatically reopen closed tasks. Remote task creation is an explicit ledger operation, separate from nightly analytics.

## Evaluation gate

Every push/PR executes 40 synthetic notes, including ten challenge cases, and 20 synthetic research accounts. The rules regression gate blocks an absolute recall decrease over three percentage points, unsupported-field rate above 2%, or any invalid evidence quote. Dataset hashes must match the reviewed baseline; a changed corpus requires review, not silently accepting new numbers. The CI runs the extractor, not cached predictions.

Input and source fingerprints normalize UTF-8 text to LF line endings. A Windows checkout and GitHub's source archive must produce the same content identity; the public archive is checked separately from the development tree.

“Hallucination rate” in this small harness means emitted field/value pairs that do not exactly match gold. Paraphrases can be penalized; semantic judges and human calibration are future work. Two-model comparisons remain pending until a provider run is explicitly funded or a local model is available. API prices are not hard-coded: token counts are recorded and cost stays null without an explicit price basis.

## Deployment and access

The UI is a single-operator, loopback workbench, not an internet-hosted CRM. Mutation endpoints require an operator token and reject foreign origins; Host checks reduce DNS rebinding exposure. Container ports bind to 127.0.0.1. Do not expose it without SSO, role-based access, tenant isolation, retention and encryption policies. Raw runtime files, caches, dbt build outputs and `.env` are ignored. Delete `runtime/` to remove local demo state; apply approved retention to genuine calls.

Slack Socket Mode uses Slack's authenticated connection. Only allowlisted reviewer IDs may request briefs, post review cards, edit or approve. Responses are ephemeral except explicit review cards in the configured channel. No Slack connection or message was sent during this build.

## Model changes

Use `--provider rules|openai|ollama`; retain model name, prompt version, token usage and measured latency. Run the same frozen cases, inspect every changed prediction, and keep provider-specific reports in separate result directories. Do not market a rule-only CI result as an LLM quality guarantee. Set spend limits at the provider account; the client disables automatic SDK retries but is not a monetary budget enforcer.
