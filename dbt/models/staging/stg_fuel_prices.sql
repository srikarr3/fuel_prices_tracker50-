-- ==============================================================================
-- STAGING MODEL: stg_fuel_prices
-- ==============================================================================

with source_data as (
    select * 
    from {{ source('public', 'raw_fuel_prices') }}
),

cleansed as (
    select
        id as raw_price_id,
        trim(city) as city,
        trim(state) as state,
        cast(petrol_price as numeric(8, 2)) as petrol_price,
        cast(diesel_price as numeric(8, 2)) as diesel_price,
        cast(scraped_date as date) as price_date,
        created_at as ingested_at
    from source_data
)

select * 
from cleansed
