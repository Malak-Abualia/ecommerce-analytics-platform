-- Order fact table: one row per order line, the grain analysts query most often.
select
    o.order_id,
    o.customer_id,
    o.product_id,
    o.order_date,
    o.status,
    o.quantity,
    o.unit_price,
    o.line_amount,
    date_trunc('day', o.order_date)   as order_day,
    date_trunc('month', o.order_date) as order_month
from {{ ref('stg_orders') }} o
