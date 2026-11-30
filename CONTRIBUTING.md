# Contributing

Start with `make setup`, `make seed`, `make test`, and `make eval`. Use synthetic data in issues and screenshots. Do not attach genuine sales calls, CRM exports or credentials.

Good changes include independently labeled extraction edge cases, ambiguity-aware evidence checks, and a reconciliation UI. Include the failure a change fixes and retain any baseline misses. Prompt/provider changes need fresh predictions against the frozen cases; do not loosen thresholds to make a patch green.

No tests require a HubSpot, Slack, Stripe or LLM credential. Live acceptance tests belong in your own developer test accounts and should be described separately from mocked CI contracts.
