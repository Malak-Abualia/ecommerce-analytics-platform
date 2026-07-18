-- Customer dimension: one row per customer with lifetime aggregates.
with customers as (
    select * from {{ ref('stg_customers') }}
),

order_stats as (
    select
        customer_id,
        count(distinct order_id)          as lifetime_orders,
        sum(line_amount)                  as lifetime_revenue,
        min(order_date)                   as first_order_date,
        max(order_date)                   as most_recent_order_date
    from {{ ref('stg_orders') }}
    group by customer_id
)

select
    c.customer_id,
    c.email,
    c.full_name,
    c.country_code,
    c.signup_date,
    coalesce(o.lifetime_orders, 0)          as lifetime_orders,
    coalesce(o.lifetime_revenue, 0)         as lifetime_revenue,
    o.first_order_date,
    o.most_recent_order_date
from customers c
left join order_stats o on c.customer_id = o.customer_id
