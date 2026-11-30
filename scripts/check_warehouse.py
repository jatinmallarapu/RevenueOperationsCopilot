"""Assert known cohort outcomes, including missing data, after running real dbt SQL."""

from collections import Counter

from gtm_copilot.config import runtime
from gtm_copilot.warehouse.build import health

counts = Counter(r["health_flag"] for r in health(runtime()))
assert counts == {"churn_risk": 5, "expansion": 5, "healthy": 9, "insufficient_data": 1}, counts
print(dict(counts))
