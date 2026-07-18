-- Pre-aggregated daily sales mart for dashboards/BI tools (avoids scanning
-- the full fact table for every "revenue over time" chart).
select
    order_day,
    count(distinct order_id)         as order_count,
    count(distinct customer_id)      as unique_customers,
    sum(quantity)                    as units_sold,
    sum(line_amount)                 as gross_revenue,
    round(sum(line_amount) / nullif(count(distinct order_id), 0), 2) as avg_order_value
from {{ ref('fct_orders') }}
where status not in ('cancelled', 'refunded')
group by order_day
order by order_day
