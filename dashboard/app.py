"""Sample analytics dashboard, reading directly from the dbt marts schema.

Deliberately simple (Streamlit, not a full BI tool) but reads real
aggregates the pipeline produces (`marts.mart_daily_sales`,
`marts.dim_products`, `marts.dim_customers`), so it doubles as a smoke
test that the whole stack -- ingestion, dbt, Postgres -- actually
produced usable data.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine

from ecommerce_analytics.config.settings import get_settings

st.set_page_config(page_title="E-Commerce Analytics", layout="wide")


@st.cache_resource
def get_engine():
    settings = get_settings()
    return create_engine(settings.database.sqlalchemy_url)


@st.cache_data(ttl=60)
def load_daily_sales() -> pd.DataFrame:
    return pd.read_sql("SELECT * FROM marts.mart_daily_sales ORDER BY order_day", get_engine())


@st.cache_data(ttl=60)
def load_top_products(limit: int = 10) -> pd.DataFrame:
    return pd.read_sql(
        f"SELECT * FROM marts.dim_products ORDER BY gross_revenue DESC LIMIT {limit}", get_engine()
    )


@st.cache_data(ttl=60)
def load_top_customers(limit: int = 10) -> pd.DataFrame:
    return pd.read_sql(
        f"SELECT * FROM marts.dim_customers ORDER BY lifetime_revenue DESC LIMIT {limit}", get_engine()
    )


st.title("E-Commerce Analytics")
st.caption("Sample dashboard reading from dbt marts (staging -> marts, populated by the Airflow ELT pipeline)")

try:
    daily = load_daily_sales()
    top_products = load_top_products()
    top_customers = load_top_customers()
except Exception as exc:  # noqa: BLE001
    st.error(
        "Could not read from the warehouse. Make sure the pipeline has run "
        f"(`make seed-data && make up && make dbt-run`). Details: {exc}"
    )
    st.stop()

col1, col2, col3 = st.columns(3)
col1.metric("Total Orders", int(daily["order_count"].sum()) if not daily.empty else 0)
col2.metric("Gross Revenue", f"${daily['gross_revenue'].sum():,.2f}" if not daily.empty else "$0.00")
col3.metric(
    "Avg Order Value",
    f"${daily['avg_order_value'].mean():,.2f}" if not daily.empty else "$0.00",
)

st.subheader("Daily Revenue")
if not daily.empty:
    fig = px.line(daily, x="order_day", y="gross_revenue", markers=True)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No sales data yet -- run the pipeline first.")

left, right = st.columns(2)

with left:
    st.subheader("Top Products by Revenue")
    if not top_products.empty:
        fig = px.bar(top_products, x="gross_revenue", y="product_name", orientation="h")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(top_products, use_container_width=True)
    else:
        st.info("No product data yet.")

with right:
    st.subheader("Top Customers by Lifetime Revenue")
    if not top_customers.empty:
        fig = px.bar(top_customers, x="lifetime_revenue", y="full_name", orientation="h")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(top_customers, use_container_width=True)
    else:
        st.info("No customer data yet.")
