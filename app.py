import io
import zipfile

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config(
    page_title="Pakistan E-Commerce Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📊 Pakistan E-Commerce Analytics Dashboard")
st.caption(
    "Explore sales, customers, products, payment methods, and order behavior."
)


# =========================================================
# DATA LOADING
# =========================================================
@st.cache_data(show_spinner="Loading dataset...")
def load_data(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    """Load a CSV file or the first CSV contained in a ZIP archive."""
    if file_name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
            csv_files = [
                name for name in archive.namelist()
                if name.lower().endswith(".csv")
            ]
            if not csv_files:
                raise ValueError("The ZIP archive does not contain a CSV file.")

            with archive.open(csv_files[0]) as csv_file:
                data = pd.read_csv(csv_file, low_memory=False)
    else:
        data = pd.read_csv(io.BytesIO(file_bytes), low_memory=False)

    data.columns = (
        data.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "_", regex=False)
        .str.replace("-", "_", regex=False)
    )

    return data


def first_existing_column(data: pd.DataFrame, candidates: list[str]):
    """Return the first candidate column present in the dataframe."""
    return next((col for col in candidates if col in data.columns), None)


uploaded_file = st.sidebar.file_uploader(
    "Upload dataset (CSV or ZIP)",
    type=["csv", "zip"],
)

if uploaded_file is not None:
    try:
        df = load_data(uploaded_file.getvalue(), uploaded_file.name)
    except Exception as exc:
        st.error(f"Could not read the uploaded dataset: {exc}")
        st.stop()
else:
    st.info(
        "Upload your Pakistan e-commerce CSV or ZIP dataset using the "
        "file uploader in the sidebar."
    )
    st.stop()

if df.empty:
    st.error("The uploaded dataset is empty.")
    st.stop()

# Convert known date columns when present.
date_col = first_existing_column(
    df, ["created_at", "order_date", "date", "working_date"]
)
if date_col:
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

# Convert common numeric fields when present.
for col in [
    "grand_total", "price", "qty_ordered", "discount_amount",
    "customer_id", "item_id"
]:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

revenue_col = first_existing_column(
    df, ["grand_total", "calculated_sales"]
)
order_id_col = first_existing_column(
    df, ["increment_id", "order_id"]
)
customer_id_col = first_existing_column(df, ["customer_id"])
quantity_col = first_existing_column(df, ["qty_ordered"])
category_col = first_existing_column(
    df, ["category_name_1", "category", "category_name"]
)
payment_col = first_existing_column(
    df, ["payment_method", "payment_type"]
)
status_col = first_existing_column(df, ["status", "order_status"])
sku_col = first_existing_column(df, ["sku"])

# =========================================================
# SIDEBAR FILTERS
# =========================================================
st.sidebar.header("🔎 Dashboard Filters")
filtered_df = df.copy()

if date_col and filtered_df[date_col].notna().any():
    valid_dates = filtered_df[date_col].dropna()
    min_date = valid_dates.min().date()
    max_date = valid_dates.max().date()

    selected_dates = st.sidebar.date_input(
        "Order date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if isinstance(selected_dates, (tuple, list)) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
        filtered_df = filtered_df[
            filtered_df[date_col].dt.date.between(start_date, end_date)
        ]

for col in [status_col, payment_col, category_col]:
    if col:
        options = sorted(filtered_df[col].dropna().astype(str).unique().tolist())
        selected = st.sidebar.multiselect(
            f"Filter: {col.replace('_', ' ').title()}",
            options=options,
        )
        if selected:
            filtered_df = filtered_df[
                filtered_df[col].astype(str).isin(selected)
            ]

if filtered_df.empty:
    st.warning("No records match the selected filters.")
    st.stop()

# =========================================================
# ORDER-LEVEL DATA
# =========================================================
# If grand_total is repeated on every item row, count it once per order.
if order_id_col and revenue_col == "grand_total":
    order_level_df = filtered_df.drop_duplicates(subset=[order_id_col]).copy()
else:
    order_level_df = filtered_df.copy()

if revenue_col:
    total_revenue = (
        order_level_df[revenue_col].fillna(0).sum()
        if revenue_col in order_level_df.columns else 0
    )
    average_order_value = (
        order_level_df[revenue_col].mean()
        if order_level_df[revenue_col].notna().any() else 0
    )
else:
    total_revenue = 0
    average_order_value = 0

total_orders = (
    filtered_df[order_id_col].nunique()
    if order_id_col else len(filtered_df)
)
total_customers = (
    filtered_df[customer_id_col].nunique()
    if customer_id_col else 0
)
total_quantity = (
    filtered_df[quantity_col].fillna(0).sum()
    if quantity_col else 0
)

# =========================================================
# KPI CARDS
# =========================================================
st.subheader("📌 Business Performance Overview")
k1, k2, k3, k4, k5 = st.columns(5)

k1.metric("Total Revenue", f"{total_revenue:,.2f}")
k2.metric("Total Orders", f"{total_orders:,.0f}")
k3.metric("Total Customers", f"{total_customers:,.0f}")
k4.metric("Average Order Value", f"{average_order_value:,.2f}")
k5.metric("Quantity Ordered", f"{total_quantity:,.0f}")

st.divider()

# =========================================================
# DASHBOARD TABS
# =========================================================
sales_tab, customer_tab, product_tab, payment_tab, data_tab = st.tabs(
    [
        "📈 Sales Analysis",
        "👥 Customer Analysis",
        "🛍️ Product Analysis",
        "💳 Payment Analysis",
        "📋 Dataset Explorer",
    ]
)

# ------------------------- SALES -------------------------
with sales_tab:
    st.subheader("Sales Performance")

    if revenue_col:
        left, right = st.columns(2)

        with left:
            if date_col and filtered_df[date_col].notna().any():
                trend_data = filtered_df.dropna(subset=[date_col]).copy()
                trend_data["year_month"] = (
                    trend_data[date_col].dt.to_period("M").astype(str)
                )

                # Use order-level totals for overall revenue trend.
                if order_id_col and revenue_col == "grand_total":
                    trend_data = trend_data.drop_duplicates(
                        subset=[order_id_col]
                    )

                monthly = (
                    trend_data.groupby("year_month", as_index=False)[revenue_col]
                    .sum()
                )
                fig = px.line(
                    monthly,
                    x="year_month",
                    y=revenue_col,
                    markers=True,
                    title="Monthly Revenue Trend",
                    template="plotly_white",
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("A valid date column is needed for the monthly trend.")

        with right:
            plot_data = filtered_df[revenue_col].dropna()
            if not plot_data.empty:
                fig = px.histogram(
                    x=plot_data,
                    nbins=40,
                    title="Transaction Amount Distribution",
                    labels={"x": revenue_col},
                    template="plotly_white",
                )
                st.plotly_chart(fig, use_container_width=True)

        if status_col:
            status_data = filtered_df.copy()
            if order_id_col and revenue_col == "grand_total":
                status_data = status_data.drop_duplicates(
                    subset=[order_id_col]
                )
            status_revenue = (
                status_data.groupby(status_col, as_index=False)[revenue_col]
                .sum()
            )
            fig = px.bar(
                status_revenue,
                x=status_col,
                y=revenue_col,
                color=status_col,
                title="Revenue by Order Status",
                template="plotly_white",
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No revenue column was found in this dataset.")

# ----------------------- CUSTOMERS -----------------------
with customer_tab:
    st.subheader("Customer Insights")

    if customer_id_col:
        customer_summary = (
            filtered_df.groupby(customer_id_col)
            .size()
            .reset_index(name="transaction_rows")
        )

        left, right = st.columns(2)

        with left:
            fig = px.histogram(
                customer_summary,
                x="transaction_rows",
                nbins=30,
                title="Customer Purchase Frequency",
                template="plotly_white",
            )
            st.plotly_chart(fig, use_container_width=True)

        with right:
            customer_summary["customer_type"] = np.where(
                customer_summary["transaction_rows"] > 1,
                "Returning",
                "One-time",
            )
            type_summary = (
                customer_summary["customer_type"]
                .value_counts()
                .rename_axis("Customer Type")
                .reset_index(name="Customers")
            )
            fig = px.pie(
                type_summary,
                names="Customer Type",
                values="Customers",
                hole=0.45,
                title="Customer Type Distribution",
            )
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("**Top 10 Customers by Transaction Rows**")
        st.dataframe(
            customer_summary.sort_values(
                "transaction_rows", ascending=False
            ).head(10),
            use_container_width=True,
        )
    else:
        st.info("No customer ID column was found.")

# ------------------------ PRODUCTS ------------------------
with product_tab:
    st.subheader("Product and Category Insights")

    if category_col:
        category_counts = (
            filtered_df[category_col]
            .fillna("Unknown")
            .value_counts()
            .head(20)
            .rename_axis("Category")
            .reset_index(name="Records")
        )
        fig = px.bar(
            category_counts,
            x="Category",
            y="Records",
            title="Top 20 Categories by Record Count",
            template="plotly_white",
        )
        fig.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

        if revenue_col:
            category_revenue_data = filtered_df.copy()
            if order_id_col and revenue_col == "grand_total":
                st.caption(
                    "Category revenue uses transaction rows because an order "
                    "may contain items from multiple categories. Order totals "
                    "should not be summed by category when repeated per item."
                )
            category_revenue = (
                category_revenue_data.groupby(category_col, as_index=False)[
                    revenue_col
                ].sum()
                .sort_values(revenue_col, ascending=False)
                .head(20)
            )
            fig = px.bar(
                category_revenue,
                x=category_col,
                y=revenue_col,
                title="Top Categories by Recorded Revenue",
                template="plotly_white",
            )
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No product category column was found.")

    if sku_col and quantity_col:
        top_skus = (
            filtered_df.groupby(sku_col, as_index=False)[quantity_col]
            .sum()
            .sort_values(quantity_col, ascending=False)
            .head(10)
        )
        fig = px.bar(
            top_skus,
            x=sku_col,
            y=quantity_col,
            title="Top 10 SKUs by Quantity Ordered",
            template="plotly_white",
        )
        st.plotly_chart(fig, use_container_width=True)

# ------------------------ PAYMENTS ------------------------
with payment_tab:
    st.subheader("Payment Insights")

    if payment_col:
        payment_counts = (
            filtered_df[payment_col]
            .fillna("Unknown")
            .value_counts()
            .rename_axis("Payment Method")
            .reset_index(name="Transactions")
        )

        left, right = st.columns(2)

        with left:
            fig = px.pie(
                payment_counts,
                names="Payment Method",
                values="Transactions",
                hole=0.4,
                title="Payment Method Distribution",
            )
            st.plotly_chart(fig, use_container_width=True)

        with right:
            fig = px.bar(
                payment_counts,
                x="Payment Method",
                y="Transactions",
                color="Payment Method",
                title="Transactions by Payment Method",
            )
            st.plotly_chart(fig, use_container_width=True)

        if revenue_col:
            payment_revenue_data = filtered_df.copy()
            if order_id_col and revenue_col == "grand_total":
                payment_revenue_data = payment_revenue_data.drop_duplicates(
                    subset=[order_id_col]
                )
            payment_revenue = (
                payment_revenue_data.groupby(payment_col, as_index=False)[
                    revenue_col
                ].sum()
            )
            fig = px.bar(
                payment_revenue,
                x=payment_col,
                y=revenue_col,
                title="Order Revenue by Payment Method",
                template="plotly_white",
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No payment method column was found.")

# ---------------------- DATA EXPLORER ----------------------
with data_tab:
    st.subheader("Filtered Dataset")
    st.write(
        f"Showing **{len(filtered_df):,}** rows from "
        f"**{len(df):,}** total rows."
    )
    st.dataframe(filtered_df.head(2000), use_container_width=True, height=450)

    csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇️ Download Filtered Dataset",
        data=csv_bytes,
        file_name="filtered_ecommerce_data.csv",
        mime="text/csv",
    )

    st.subheader("Dataset Summary")
    st.dataframe(
        filtered_df.describe(include="all").T,
        use_container_width=True,
    )

st.divider()
st.caption("Built with Streamlit, Pandas, NumPy, and Plotly.")
