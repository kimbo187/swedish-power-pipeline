-- Electricity production and consumption in Sweden, in MW.
select
    timestamp_utc,
    cast(nuclear as double) as nuclear_mw,
    cast(hydro_water_reservoir as double) as hydro_mw,
    cast(wind_onshore as double) as wind_mw,
    cast(solar as double) as solar_mw,
    cast(load as double) as load_mw
from read_parquet('{{ var("raw_path") }}/production/*.parquet')
where nuclear is not null
qualify row_number() over (partition by timestamp_utc order by nuclear) = 1
