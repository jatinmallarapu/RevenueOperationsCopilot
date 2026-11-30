-- A complete weekly spine makes an observed zero different from a missing feed.
select account_id, week::date as week, active_users::integer as active_users
from raw_usage
