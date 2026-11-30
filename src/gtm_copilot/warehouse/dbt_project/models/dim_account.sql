-- Stable account IDs, rather than company names, join three independent systems.
select account_id, name, domain, renewal_date::date as renewal_date,
       seats_used::integer as seats_used, seats_purchased::integer as seats_purchased
from raw_accounts
