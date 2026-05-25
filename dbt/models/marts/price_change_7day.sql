-- ==============================================================================
-- MART MODEL: price_change_7day
-- ==============================================================================

with staged as (
    select * 
    from {{ ref('stg_fuel_prices') }}
),

lagged as (
    select
        city,
        state,
        price_date,
        petrol_price,
        diesel_price,
        -- Fetch the price from exactly 7 loads ago for the same city
        lag(petrol_price, 7) over (partition by city order by price_date) as petrol_price_7d_ago,
        lag(diesel_price, 7) over (partition by city order by price_date) as diesel_price_7d_ago
    from staged
),

calculations as (
    select
        city,
        state,
        price_date,
        
        petrol_price,
        petrol_price_7d_ago,
        round(petrol_price - petrol_price_7d_ago, 2) as petrol_abs_change,
        case 
            when petrol_price_7d_ago > 0 
            then round(((petrol_price - petrol_price_7d_ago) / petrol_price_7d_ago) * 100, 2)
            else 0.00
        end as petrol_pct_change,
        
        diesel_price,
        diesel_price_7d_ago,
        round(diesel_price - diesel_price_7d_ago, 2) as diesel_abs_change,
        case 
            when diesel_price_7d_ago > 0 
            then round(((diesel_price - diesel_price_7d_ago) / diesel_price_7d_ago) * 100, 2)
            else 0.00
        end as diesel_pct_change
    from lagged
)

select * 
from calculations
order by city, price_date
