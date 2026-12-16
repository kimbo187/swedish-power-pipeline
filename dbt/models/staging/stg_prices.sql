-- Day-ahead price for bidding zone SE4. Hourly until October 2025, then every 15 minutes.
select
    timestamp_utc,
    cast(day_ahead_price as double) as price_eur_mwh
from read_parquet('{{ var("raw_path") }}/price/*.parquet')
where day_ahead_price is not null
qualify row_number() over (partition by timestamp_utc order by day_ahead_price) = 1
