-- One row per month, based on complete days.
select
    date_trunc('month', date_local) as month,
    count(price_eur_mwh) as price_days,
    avg(price_eur_mwh) as price_eur_mwh,
    sum(negative_price_hours) as negative_price_hours,
    avg(nuclear_mw) as nuclear_mw,
    avg(wind_mw) as wind_mw,
    avg(load_mw) as load_mw
from {{ ref('fct_power_daily') }}
group by 1
