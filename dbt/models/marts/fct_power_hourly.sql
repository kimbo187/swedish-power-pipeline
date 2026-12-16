-- One row per hour. Values within the hour are averaged, so 15-minute and hourly data match.
with prices as (
    select
        date_trunc('hour', timestamp_utc) as hour_utc,
        avg(price_eur_mwh) as price_eur_mwh
    from {{ ref('stg_prices') }}
    group by 1
),

production as (
    select
        date_trunc('hour', timestamp_utc) as hour_utc,
        avg(nuclear_mw) as nuclear_mw,
        avg(hydro_mw) as hydro_mw,
        avg(wind_mw) as wind_mw,
        avg(solar_mw) as solar_mw,
        avg(load_mw) as load_mw
    from {{ ref('stg_production') }}
    group by 1
)

select
    hour_utc,
    cast(timezone('Europe/Stockholm', timezone('UTC', hour_utc)) as date) as date_local,
    prices.price_eur_mwh,
    production.* exclude (hour_utc)
from prices
full join production using (hour_utc)
