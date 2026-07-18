-- Cleans and types raw customer records loaded by the Python ingestion layer.
with source as (
    select * from {{ source('raw', 'customers') }}
),

renamed as (
    select
        customer_id,
        lower(trim(email))        as email,
        trim(full_name)           as full_name,
        upper(country)            as country_code,
        signup_date::timestamp    as signup_date
    from source
    where customer_id is not null
)

select * from renamed
