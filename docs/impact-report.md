# Impact report

## Claim ledger

| Claim | Status | Evidence / next measurement |
|---|---|---|
| Extraction quality | Measured on software fixtures | `evals/results/report.json`, per-case predictions |
| Research citation validity | Measured on synthetic page fixtures | `evals/results/research.json` |
| Customer-health logic | Actual DuckDB/dbt execution | SQL models, cohort assertions and dbt tests |
| Human time saved | **Not measured** | Recruit 2–5 willing testers; time paired tasks |
| Revenue or pipeline created | **Not measured** | Demo deal amounts are synthetic |
| Two-model cost/quality comparison | **Not run** | No paid API calls authorized or made |
| HubSpot and Slack live trial | **Pending test accounts** | Mocked contracts are not a live trial |

## Study protocol ready to run

Give each consenting tester five synthetic deals with comparable but different call notes. Counterbalance manual-first and assistant-first order. Record task start/end, final field correctness, corrections and whether a deal was actually saved. Avoid having someone repeat exactly the same notes, which makes the second condition easier through memory. Record optional feedback: would you use it, what was confusing, what is missing? Collect no personal customer notes.

Store only anonymous tester IDs and durations in `data/study/timings.csv`, outside version control by default. Report the number of people and tasks, median and interquartile time, correction rates, and all excluded tasks with reasons. Do not multiply a software latency by an assumed manual duration and call it human time saved.

The dashboard's completeness metric divides populated core MEDDICC fields by seven fields per seeded deal. Next-step and close-date fields are useful, but excluded from that denominator. A local before/after completeness increase means fields were populated in the demo, not that deals became qualified or that revenue increased.

See [failure analysis](failure-analysis.md) for the known extraction limits and [build vs buy](build-vs-buy.md) for an explicitly hypothetical break-even calculation.
