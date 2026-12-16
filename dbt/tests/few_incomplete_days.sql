-- Single gaps in the source are accepted, but not more than 2 percent of the days.
{{ config(severity='error') }}
select
    avg(case when price_eur_mwh is null then 1 else 0 end) as missing_price,
    avg(case when nuclear_mw is null then 1 else 0 end) as missing_production
from {{ ref('fct_power_daily') }}
where date_local < (select max(date_local) - 2 from {{ ref('fct_power_daily') }})
having missing_price > 0.02 or missing_production > 0.02
