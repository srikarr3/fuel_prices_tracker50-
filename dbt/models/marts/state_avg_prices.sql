-- ==============================================================================
-- MART MODEL: state_avg_prices
-- ==============================================================================

with staged as (
    select * 
    from {{ ref('stg_fuel_prices') }}
),

weekly_grouped as (
    select
        state,
        -- Truncate dates to the starting day of the week (Monday)
        cast(date_trunc('week', price_date) as date) as price_week,
        round(avg(petrol_price), 2) as avg_petrol_price,
        round(avg(diesel_price), 2) as avg_diesel_price,
        count(distinct city) as active_cities_count
    from staged
    group by state, date_trunc('week', price_date)
)

select * 
from weekly_grouped
order by state, price_week
