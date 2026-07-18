-- Cleans and types raw product records loaded by the Python ingestion layer.
with source as (
    select * from {{ source('raw', 'products') }}
),

renamed as (
    select
        product_id,
        sku,
        trim(name)              as product_name,
        lower(trim(category))   as category,
        unit_price::numeric(12, 2) as unit_price
    from source
    where product_id is not null
      and unit_price >= 0
)

select * from renamed
