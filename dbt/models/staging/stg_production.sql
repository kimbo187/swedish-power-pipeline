-- Electricity production and consumption in Sweden, in MW.
--
-- Rows with more nuclear output than the country has capacity for are left out. In the source,
-- this happens on 27 October 2024, when the clocks changed and two hours were counted twice.
select
    timestamp_utc,
    cast(nuclear as double) as nuclear_mw,
    cast(hydro_water_reservoir as double) as hydro_mw,
    cast(wind_onshore as double) as wind_mw,
    cast(solar as double) as solar_mw,
    cast(load as double) as load_mw
from read_parquet('{{ var("raw_path") }}/production/*.parquet')
where nuclear <= {{ var('nuclear_capacity_mw') }}
qualify row_number() over (partition by timestamp_utc order by nuclear) = 1
