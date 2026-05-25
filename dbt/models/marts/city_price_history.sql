-- ==============================================================================
-- MART MODEL: city_price_history
-- ==============================================================================

with staged as (
    select * 
    from {{ ref('stg_fuel_prices') }}
)

select
    city,
    state,
    price_date,
    petrol_price,
    diesel_price
from staged
order by city, price_date
