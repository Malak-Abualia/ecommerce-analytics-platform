-- Product dimension enriched with sales performance.
with products as (
    select * from {{ ref('stg_products') }}
),

sales as (
    select
        product_id,
        sum(quantity)      as units_sold,
        sum(line_amount)   as gross_revenue
    from {{ ref('stg_orders') }}
    group by product_id
)

select
    p.product_id,
    p.sku,
    p.product_name,
    p.category,
    p.unit_price,
    coalesce(s.units_sold, 0)     as units_sold,
    coalesce(s.gross_revenue, 0)  as gross_revenue
from products p
left join sales s on p.product_id = s.product_id
