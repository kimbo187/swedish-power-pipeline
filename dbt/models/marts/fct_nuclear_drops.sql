-- Periods when nuclear output was clearly below the week before. The data does not say why,
-- so a period can be planned maintenance, a fault or a reduction because of low prices.
with compared as (
    select
        date_local,
        nuclear_mw,
        price_eur_mwh,
        avg(nuclear_mw) over previous_week as nuclear_before_mw,
        count(nuclear_mw) over previous_week as days_before,
        avg(price_eur_mwh) over previous_week as price_before
    from {{ ref('fct_power_daily') }}
    window previous_week as (
        order by date_local
        range between interval 7 days preceding and interval 1 day preceding
    )
),

drops as (
    select *
    from compared
    where days_before = 7
        and nuclear_before_mw - nuclear_mw >= {{ var('nuclear_drop_mw') }}
),

periods as (
    select
        *,
        date_local - cast(row_number() over (order by date_local) as integer) as period
    from drops
)

select
    min(date_local) as start_date,
    max(date_local) as end_date,
    count(*) as days,
    max(nuclear_before_mw - nuclear_mw) as largest_drop_mw,
    arg_min(nuclear_before_mw, date_local) as nuclear_before_mw,
    min(nuclear_mw) as nuclear_min_mw,
    arg_min(price_before, date_local) as price_before,
    avg(price_eur_mwh) as price_during
from periods
group by period
