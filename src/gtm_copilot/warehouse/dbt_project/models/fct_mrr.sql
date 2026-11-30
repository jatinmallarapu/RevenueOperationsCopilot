-- Demo billing consists of monthly recurring lines, not total cash collections.
select account_id, sum(amount_usd)::double as mrr
from raw_billing where status = 'paid' and recurring and currency = 'usd'
group by account_id
