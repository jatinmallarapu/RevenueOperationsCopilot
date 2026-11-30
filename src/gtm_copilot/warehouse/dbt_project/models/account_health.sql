-- Freeze the observation date so a recruiter rerunning the demo gets the same cohorts.
with usage as (
  select account_id,
    avg(active_users) filter(where week > date '{{ var("as_of") }}' - interval 28 day and week <= date '{{ var("as_of") }}') as au_last4,
    avg(active_users) filter(where week > date '{{ var("as_of") }}' - interval 84 day and week <= date '{{ var("as_of") }}' - interval 28 day) as au_prev8,
    count(*) filter(where week > date '{{ var("as_of") }}' - interval 28 day and week <= date '{{ var("as_of") }}') as recent_weeks,
    count(*) filter(where week > date '{{ var("as_of") }}' - interval 84 day and week <= date '{{ var("as_of") }}' - interval 28 day) as prior_weeks
  from {{ ref('fct_usage_weekly') }} group by account_id
)
select a.*, m.mrr, u.au_last4, u.au_prev8,
  u.au_last4 / nullif(u.au_prev8,0) as usage_trend,
  case when coalesce(u.recent_weeks,0) < 4 or coalesce(u.prior_weeks,0) < 8 then 'insufficient_data'
    when a.renewal_date < date '{{ var("as_of") }}' then 'renewal_overdue'
    when u.au_prev8 > 0 and u.au_last4/u.au_prev8 < 0.7
      and a.renewal_date <= date '{{ var("as_of") }}' + interval 90 day then 'churn_risk'
    when a.seats_purchased > 0 and a.seats_used::double/a.seats_purchased >= 0.9 then 'expansion'
    else 'healthy' end as health_flag
from {{ ref('dim_account') }} a
left join usage u using(account_id)
left join {{ ref('fct_mrr') }} m using(account_id)
