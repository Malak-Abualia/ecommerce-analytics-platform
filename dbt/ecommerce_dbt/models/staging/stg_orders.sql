-- Cleans and types raw order-line records loaded by the Python ingestion layer.
-- One row per (order_id, product_id) line item, mirroring the `order_lines` table.
with orders as (
    select * from {{ source('raw', 'orders') }}
),

order_lines as (
    select * from {{ source('raw', 'order_lines') }}
),

joined as (
    select
        o.order_id,
        o.customer_id,
        o.order_date::timestamp as order_date,
        o.status,
        ol.product_id,
        ol.quantity,
        ol.unit_price::numeric(12, 2) as unit_price,
        (ol.quantity * ol.unit_price)::numeric(12, 2) as line_amount
    from orders o
    inner join order_lines ol on o.order_id = ol.order_id
    where o.order_id is not null
      and ol.quantity > 0
)

select * from joined
