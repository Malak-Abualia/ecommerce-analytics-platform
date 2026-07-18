# Data Model

## Schemas

| Schema    | Owner              | Contents                                             |
|-----------|--------------------|-------------------------------------------------------|
| `raw`     | Python application | Landing tables, upserted by `IngestionService`         |
| `ops`     | Python application | `pipeline_runs` — operational run history              |
| `staging` | dbt                 | Cleaned/typed views, 1:1 with raw sources               |
| `marts`   | dbt                 | Fact/dimension tables for analytics consumption          |

## Entity-relationship summary

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_LINES : contains
    PRODUCTS ||--o{ ORDER_LINES : "referenced by"

    CUSTOMERS {
        string customer_id PK
        string email
        string full_name
        string country
        timestamp signup_date
    }
    PRODUCTS {
        string product_id PK
        string sku
        string name
        string category
        numeric unit_price
    }
    ORDERS {
        string order_id PK
        string customer_id FK
        timestamp order_date
        string status
    }
    ORDER_LINES {
        int id PK
        string order_id FK
        string product_id FK
        int quantity
        numeric unit_price
    }
```

## Mart layer

| Table                  | Grain                        | Purpose                                             |
|-------------------------|------------------------------|------------------------------------------------------|
| `marts.dim_customers`   | 1 row per customer            | Lifetime order count/revenue for CRM/BI              |
| `marts.dim_products`    | 1 row per product             | Units sold / gross revenue per SKU                    |
| `marts.fct_orders`      | 1 row per order line          | Primary analytical fact table                          |
| `marts.mart_daily_sales`| 1 row per calendar day        | Pre-aggregated daily KPIs powering the dashboard        |
