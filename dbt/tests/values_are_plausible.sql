-- The market has price limits, and Sweden has about 7,000 MW of nuclear capacity.
select *
from {{ ref('fct_power_hourly') }}
where price_eur_mwh not between -500 and 5000
    or nuclear_mw not between 0 and 7500
    or load_mw not between 3000 and 35000
