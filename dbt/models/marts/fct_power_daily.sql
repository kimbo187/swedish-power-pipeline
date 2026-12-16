-- One row per Swedish calendar day. Days that are not complete get no average.
with daily as (
    select
        date_local,
        -- 23 or 25 hours on the days when the clocks change
        date_diff(
            'hour',
            timezone('Europe/Stockholm', cast(date_local as timestamp)),
            timezone('Europe/Stockholm', cast(date_local + 1 as timestamp))
        ) as hours_in_day,
        count(price_eur_mwh) as price_hours,
        count(nuclear_mw) as production_hours,
        avg(price_eur_mwh) as price_eur_mwh,
        min(price_eur_mwh) as price_min,
        max(price_eur_mwh) as price_max,
        count(*) filter (where price_eur_mwh < 0) as negative_price_hours,
        avg(nuclear_mw) as nuclear_mw,
        avg(hydro_mw) as hydro_mw,
        avg(wind_mw) as wind_mw,
        avg(solar_mw) as solar_mw,
        avg(load_mw) as load_mw
    from {{ ref('fct_power_hourly') }}
    group by 1
)

select
    date_local,
    price_hours,
    production_hours,
    {% for column in ['price_eur_mwh', 'price_min', 'price_max', 'negative_price_hours'] -%}
    case when price_hours = hours_in_day then {{ column }} end as {{ column }},
    {% endfor -%}
    {% for column in ['nuclear_mw', 'hydro_mw', 'wind_mw', 'solar_mw', 'load_mw'] -%}
    case when production_hours = hours_in_day then {{ column }} end as {{ column }}
    {%- if not loop.last %},{% endif %}
    {% endfor %}
from daily
