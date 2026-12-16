-- The market has price limits, and production and consumption have physical limits.
select *
from {{ ref('fct_power_hourly') }}
where price_eur_mwh not between -500 and 5000
    or nuclear_mw not between 0 and {{ var('nuclear_capacity_mw') }}
    or load_mw not between 3000 and 35000
