-- ==============================================================================
-- MART MODEL: most_expensive_cities
-- ==============================================================================

with staged as (
    select * 
    from {{ ref('stg_fuel_prices') }}
),

latest_date as (
    select max(price_date) as max_date 
    from staged
),

ranked_prices as (
    select
        s.city,
        s.state,
        s.price_date,
        s.petrol_price,
        s.diesel_price,
        row_number() over (order by s.petrol_price desc, s.city) as petrol_rank
    from staged s
    join latest_date ld on s.price_date = ld.max_date
)

select
    city,
    state,
    price_date,
    petrol_price,
    diesel_price,
    petrol_rank
from ranked_prices
where petrol_rank <= 10
order by petrol_rank
