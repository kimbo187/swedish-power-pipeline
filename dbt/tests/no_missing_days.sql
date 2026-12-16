-- Every day between the first and the last must exist.
select date_diff('day', min(date_local), max(date_local)) + 1 as expected, count(*) as actual
from {{ ref('fct_power_daily') }}
having expected <> actual
