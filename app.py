
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

import zipfile
import io
import os

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Pakistan Ecommerce Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# CUSTOM CSS
# ==========================================

st.markdown("""
<style>
    .main {
        background-color: #f8fafc;
    }

    [data-testid="stMetric"] {
        background-color: white;
        padding: 18px;
        border-radius: 12px;
        border: 1px solid #e2e8f0;
    }

    h1, h2, h3 {
        color: #172554;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# HEADER
# ==========================================

st.title("📊 Pakistan E-Commerce Analytics Dashboard")

st.markdown("""
An interactive analytics dashboard for exploring
sales performance, customers, products, payments,
and order behavior.
""")

st.divider()

# ==========================================
# DATA LOADING
# ==========================================

@st.cache_data(show_spinner="Loading dataset...")
def load_data(file_bytes, file_name):

    if file_name.lower().endswith(".zip"):

        with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:

            csv_files = [
                f for f in z.namelist()
                if f.lower().endswith(".csv")
            ]

            if not csv_files:
                raise ValueError("No CSV found in ZIP file.")

            data = pd.read_csv(
                z.open(csv_files[0]),
                low_memory=False
            )

    else:

        data = pd.read_csv(
            io.BytesIO(file_bytes),
            low_memory=False
        )

    data.columns = (
        data.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_", regex=False)
        .str.replace("-", "_", regex=False)
    )

    return data

# Automatically load local dataset if present.
# Otherwise, allow the user to upload it.

uploaded_file = st.sidebar.file_uploader(
    "Upload Ecommerce Dataset (CSV or ZIP)",
    type=["csv", "zip"]
)

if uploaded_file is not None:

    df = load_data(
        uploaded_file.getvalue(),
        uploaded_file.name
    )

elif os.path.exists("ecommerce_cleaned.csv"):

    with open("ecommerce_cleaned.csv", "rb") as f:
        df = load_data(
            f.read(),
            "ecommerce_cleaned.csv"
        )

else:

    st.info(
        "Please upload your ecommerce CSV or ZIP dataset "
        "using the sidebar to start exploring."
    )

    st.stop()

# ==========================================
# BASIC DATA PREPARATION
# ==========================================

if "created_at" in df.columns:

    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

if "grand_total" in df.columns:

    df["grand_total"] = pd.to_numeric(
        df["grand_total"],
        errors="coerce"
    )

if "qty_ordered" in df.columns:

    df["qty_ordered"] = pd.to_numeric(
        df["qty_ordered"],
        errors="coerce"
    )

if "price" in df.columns:

    df["price"] = pd.to_numeric(
        df["price"],
        errors="coerce"
    )

# ==========================================
# SIDEBAR FILTERS
# ==========================================

st.sidebar.header("🔎 Dashboard Filters")

filtered_df = df.copy()

# Date filter

if (
    "created_at" in filtered_df.columns
    and filtered_df["created_at"].notna().any()
):

    min_date = filtered_df["created_at"].min().date()
    max_date = filtered_df["created_at"].max().date()

    date_range = st.sidebar.date_input(
        "Select Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )

    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:

        start_date, end_date = date_range

        filtered_df = filtered_df[
            filtered_df["created_at"].dt.date.between(
                start_date, end_date
            )
        ]

# Categorical filters

filter_columns = [
    "status",
    "payment_method",
    "category_name_1",
    "bi_status"
]

for col in filter_columns:

    if col in filtered_df.columns:

        values = sorted(
            filtered_df[col]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        selected_values = st.sidebar.multiselect(
            f"Filter by {col.replace('_', ' ').title()}",
            options=values,
            default=[]
        )

        if selected_values:

            filtered_df = filtered_df[
                filtered_df[col].astype(str).isin(selected_values)
            ]

# ==========================================
# KPI CALCULATIONS
# ==========================================

revenue_col = (
    "grand_total"
    if "grand_total" in filtered_df.columns
    else "calculated_sales"
    if "calculated_sales" in filtered_df.columns
    else None
)

if revenue_col:

    total_revenue = filtered_df[revenue_col].sum()

    average_order_value = filtered_df[revenue_col].mean()

else:

    total_revenue = 0
    average_order_value = 0

if "increment_id" in filtered_df.columns:

    total_orders = filtered_df["increment_id"].nunique()

elif "item_id" in filtered_df.columns:

    total_orders = len(filtered_df)

else:

    total_orders = len(filtered_df)

if "customer_id" in filtered_df.columns:

    total_customers = filtered_df["customer_id"].nunique()

else:

    total_customers = 0

if "qty_ordered" in filtered_df.columns:

    total_quantity = filtered_df["qty_ordered"].sum()

else:

    total_quantity = 0

# ==========================================
# KPI DISPLAY
# ==========================================

st.subheader("📌 Business Performance Overview")

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric(
    "Total Revenue",
    f"{total_revenue:,.0f}"
)

col2.metric(
    "Total Orders",
    f"{total_orders:,}"
)

col3.metric(
    "Total Customers",
    f"{total_customers:,}"
)

col4.metric(
    "Average Transaction",
    f"{average_order_value:,.0f}"
)

col5.metric(
    "Quantity Sold",
    f"{total_quantity:,.0f}"
)

st.divider()

# ==========================================
# TABS
# ==========================================

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Sales Analysis",
    "👥 Customer Analysis",
    "🛍️ Product Analysis",
    "💳 Payment Analysis",
    "📋 Dataset Explorer"
])

# ==========================================
# TAB 1: SALES ANALYSIS
# ==========================================

with tab1:

    st.subheader("Sales Performance")

    if revenue_col:

        col1, col2 = st.columns(2)

        with col1:

            if "created_at" in filtered_df.columns:

                trend_df = filtered_df.dropna(
                    subset=["created_at"]
                ).copy()

                trend_df["month"] = (
                    trend_df["created_at"]
                    .dt.to_period("M")
                    .astype(str)
                )

                trend = (
                    trend_df.groupby("month")[revenue_col]
                    .sum()
                    .reset_index()
                )

                fig = px.line(
                    trend,
                    x="month",
                    y=revenue_col,
                    markers=True,
                    title="Monthly Revenue Trend",
                    template="plotly_white"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        with col2:

            fig = px.histogram(
                filtered_df,
                x=revenue_col,
                nbins=40,
                title="Revenue Distribution",
                template="plotly_white"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if "status" in filtered_df.columns:

            status_sales = (
                filtered_df.groupby("status")[revenue_col]
                .sum()
                .reset_index()
            )

            fig = px.bar(
                status_sales,
                x="status",
                y=revenue_col,
                color="status",
                title="Revenue by Order Status",
                template="plotly_white"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    else:

        st.warning("No revenue column found.")

# ==========================================
# TAB 2: CUSTOMER ANALYSIS
# ==========================================

with tab2:

    st.subheader("Customer Insights")

    if "customer_id" in filtered_df.columns:

        customer_df = (
            filtered_df.groupby("customer_id")
            .size()
            .reset_index(name="orders")
        )

        col1, col2 = st.columns(2)

        with col1:

            fig = px.histogram(
                customer_df,
                x="orders",
                nbins=30,
                title="Customer Purchase Frequency",
                template="plotly_white"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with col2:

            customer_df["customer_type"] = np.where(
                customer_df["orders"] > 1,
                "Returning",
                "One-time"
            )

            customer_type = (
                customer_df["customer_type"]
                .value_counts()
                .reset_index()
            )

            customer_type.columns = [
                "Customer Type",
                "Customers"
            ]

            fig = px.pie(
                customer_type,
                names="Customer Type",
                values="Customers",
                hole=0.45,
                title="Customer Type Distribution"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.markdown("**Top 10 Customers by Purchase Frequency**")

        st.dataframe(
            customer_df.sort_values(
                "orders",
                ascending=False
            ).head(10),
            use_container_width=True
        )

    else:

        st.warning("Customer ID column unavailable.")

# ==========================================
# TAB 3: PRODUCT ANALYSIS
# ==========================================

with tab3:

    st.subheader("Product and Category Insights")

    if "category_name_1" in filtered_df.columns:

        if revenue_col:

            category_df = (
                filtered_df.groupby("category_name_1")[revenue_col]
                .sum()
                .reset_index()
                .sort_values(revenue_col, ascending=False)
            )

            fig = px.bar(
                category_df.head(20),
                x="category_name_1",
                y=revenue_col,
                color=revenue_col,
                title="Top Categories by Revenue",
                template="plotly_white"
            )

            fig.update_layout(xaxis_tickangle=-45)

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        category_count = (
            filtered_df["category_name_1"]
            .value_counts()
            .head(20)
            .reset_index()
        )

        category_count.columns = [
            "Category",
            "Records"
        ]

        fig = px.pie(
            category_count,
            names="Category",
            values="Records",
            title="Category Distribution"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    if "sku" in filtered_df.columns:

        if "qty_ordered" in filtered_df.columns:

            top_sku = (
                filtered_df.groupby("sku")["qty_ordered"]
                .sum()
                .sort_values(ascending=False)
                .head(10)
                .reset_index()
            )

            fig = px.bar(
                top_sku,
                x="sku",
                y="qty_ordered",
                title="Top 10 SKUs by Quantity Sold"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

# ==========================================
# TAB 4: PAYMENT ANALYSIS
# ==========================================

with tab4:

    st.subheader("Payment Insights")

    if "payment_method" in filtered_df.columns:

        payment_df = (
            filtered_df["payment_method"]
            .value_counts()
            .reset_index()
        )

        payment_df.columns = [
            "Payment Method",
            "Transactions"
        ]

        col1, col2 = st.columns(2)

        with col1:

            fig = px.pie(
                payment_df,
                names="Payment Method",
                values="Transactions",
                hole=0.4,
                title="Payment Method Distribution"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with col2:

            fig = px.bar(
                payment_df,
                x="Payment Method",
                y="Transactions",
                color="Payment Method",
                title="Transactions by Payment Method"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if revenue_col:

            payment_revenue = (
                filtered_df.groupby("payment_method")[revenue_col]
                .sum()
                .reset_index()
                .sort_values(revenue_col, ascending=False)
            )

            fig = px.bar(
                payment_revenue,
                x="payment_method",
                y=revenue_col,
                title="Revenue by Payment Method"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    else:

        st.warning("Payment method column unavailable.")

# ==========================================
# TAB 5: DATASET EXPLORER
# ==========================================

with tab5:

    st.subheader("Explore Filtered Dataset")

    st.write(
        f"Showing {len(filtered_df):,} records "
        f"out of {len(df):,} original records."
    )

    st.dataframe(
        filtered_df.head(1000),
        use_container_width=True,
        height=450
    )

    csv = filtered_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="⬇️ Download Filtered Dataset",
        data=csv,
        file_name="filtered_ecommerce_data.csv",
        mime="text/csv"
    )

    st.subheader("Dataset Summary")

    st.write("Rows:", filtered_df.shape[0])
    st.write("Columns:", filtered_df.shape[1])

    st.dataframe(
        filtered_df.describe(include="all").T,
        use_container_width=True
    )

# ==========================================
# FOOTER
# ==========================================

st.divider()

st.markdown(
    """
    <div style="text-align:center; color:gray;">
        Pakistan E-Commerce Analytics Dashboard |
        Built with Python, Pandas, Plotly & Streamlit
    </div>
    """,
    unsafe_allow_html=True
)
