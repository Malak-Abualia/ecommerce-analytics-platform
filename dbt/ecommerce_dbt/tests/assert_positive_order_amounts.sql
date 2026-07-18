-- Custom dbt data test (singular test): fails the run if any fact row has
-- a non-positive line amount for a non-cancelled/refunded order. dbt tests
-- pass when the query returns zero rows.
select order_id, product_id, line_amount
from {{ ref('fct_orders') }}
where line_amount <= 0
  and status not in ('cancelled', 'refunded')
