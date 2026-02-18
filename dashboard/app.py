import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# ── Configuration ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Morrisons Analytics Dashboard",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_BASE = "http://analytics-api:8000"  # Kubernetes service name, replace with localhost:8000 if running locally

# ── Helper Functions ──────────────────────────────────────────────────────────

@st.cache_data(ttl=60)
def fetch_api(endpoint):
    """Fetch data from API with caching."""
    try:
        response = requests.get(f"{API_BASE}{endpoint}", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API Error: {e}")
        return None

def format_currency(value):
    """Format number as GBP currency."""
    return f"£{value:.2f}"

# ── Page Title ────────────────────────────────────────────────────────────────

st.title("🛒 Morrisons FMCG Analytics Dashboard")
st.markdown("Real-time insights from scraped product data")

# Check API health
health = fetch_api("/health")
if not health or health.get("status") != "healthy":
    st.error("⚠️ API is unavailable. Please check if the analytics API is running.")
    st.stop()

# ── Sidebar Filters ───────────────────────────────────────────────────────────

st.sidebar.header("🔍 Filters")

# Fetch categories for filter
categories_data = fetch_api("/api/analytics/by-category")
if categories_data:
    categories = ["All"] + [cat["category"] for cat in categories_data["categories"]]
    selected_category = st.sidebar.selectbox("Category", categories)
else:
    selected_category = "All"

min_price = st.sidebar.number_input("Min Price (£)", min_value=0.0, value=0.0, step=0.5)
max_price = st.sidebar.number_input("Max Price (£)", min_value=0.0, value=50.0, step=0.5)
show_promotions_only = st.sidebar.checkbox("Promotions Only")

st.sidebar.markdown("---")
refresh_button = st.sidebar.button("🔄 Refresh Data")

# ── Summary Cards ─────────────────────────────────────────────────────────────

summary = fetch_api("/api/analytics/summary")

if summary:
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Products", f"{summary['total_products']:,}")
    
    with col2:
        st.metric("Categories", summary['total_categories'])
    
    with col3:
        avg_price = summary['avg_price'] or 0
        st.metric("Avg Price", format_currency(avg_price))
    
    with col4:
        promo_pct = (summary['products_on_promotion'] / summary['total_products'] * 100) if summary['total_products'] > 0 else 0
        st.metric("On Promotion", f"{promo_pct:.1f}%")

st.markdown("---")

# ── AI Insights Section ───────────────────────────────────────────────────────

st.header("🤖 Smart Insights")

insights = fetch_api("/api/insights")

if insights and insights.get("insights"):
    cols = st.columns(len(insights["insights"]))
    for i, insight in enumerate(insights["insights"]):
        with cols[i]:
            insight_type = insight.get("type", "info")
            if insight_type == "success":
                st.success(f"**{insight['title']}**\n\n{insight['text']}")
            elif insight_type == "warning":
                st.warning(f"**{insight['title']}**\n\n{insight['text']}")
            else:
                st.info(f"**{insight['title']}**\n\n{insight['text']}")

st.markdown("---")

# ── Charts Section ────────────────────────────────────────────────────────────

col_left, col_right = st.columns(2)

# Chart 1: Products by Category
with col_left:
    st.subheader("📊 Products by Category")
    
    if categories_data:
        df_cat = pd.DataFrame(categories_data["categories"])
        
        fig = px.bar(
            df_cat,
            x="category",
            y="product_count",
            color="avg_price",
            labels={"product_count": "Products", "category": "Category", "avg_price": "Avg Price (£)"},
            color_continuous_scale="Viridis"
        )
        fig.update_layout(xaxis_tickangle=-45, height=400)
        st.plotly_chart(fig, use_container_width=True)

# Chart 2: Price Distribution
with col_right:
    st.subheader("💰 Price Distribution")
    
    price_dist = fetch_api("/api/analytics/price-distribution")
    if price_dist:
        df_price = pd.DataFrame(price_dist["distribution"])
        
        fig = px.pie(
            df_price,
            names="price_range",
            values="count",
            hole=0.4,
            color_discrete_sequence=px.colors.sequential.RdBu
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

# Chart 3: Top Brands
st.subheader("🏆 Top Brands by Product Count")

brands_data = fetch_api("/api/analytics/top-brands?limit=15")
if brands_data:
    df_brands = pd.DataFrame(brands_data["brands"])
    
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df_brands["brand"],
        y=df_brands["product_count"],
        name="Products",
        marker_color="lightblue"
    ))
    fig.add_trace(go.Scatter(
        x=df_brands["brand"],
        y=df_brands["avg_price"],
        name="Avg Price",
        yaxis="y2",
        mode="lines+markers",
        marker_color="orange"
    ))
    
    fig.update_layout(
        xaxis_tickangle=-45,
        yaxis=dict(title="Product Count"),
        yaxis2=dict(title="Avg Price (£)", overlaying="y", side="right"),
        height=400,
        legend=dict(x=0.01, y=0.99)
    )
    st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# ── Best Deals Section ────────────────────────────────────────────────────────

st.header("🔥 Best Deals Right Now")

deals = fetch_api("/api/analytics/best-deals?limit=10")

if deals and deals.get("deals"):
    df_deals = pd.DataFrame(deals["deals"])
    
    # Format for display
    df_deals["price"] = df_deals["price"].apply(lambda x: format_currency(x))
    df_deals["mrp"] = df_deals["mrp"].apply(lambda x: format_currency(x) if x else "-")
    df_deals["discount_pct"] = df_deals["discount_pct"].apply(lambda x: f"{x:.1f}%" if x else "-")
    
    st.dataframe(
        df_deals[["name", "brand", "category", "price", "mrp", "discount_pct", "promotion"]],
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No deals available at the moment.")

st.markdown("---")

# ── Product Search & Browse ───────────────────────────────────────────────────

st.header("🔍 Product Search")

search_query = st.text_input("Search by product name or brand", placeholder="e.g., chocolate, Cadbury, milk")

if search_query:
    search_results = fetch_api(f"/api/products/search?q={search_query}&limit=50")
    
    if search_results and search_results.get("products"):
        df_search = pd.DataFrame(search_results["products"])
        st.write(f"Found {search_results['count']} products")
        
        # Format for display
        df_search["price"] = df_search["price"].apply(lambda x: format_currency(x) if x else "-")
        
        st.dataframe(
            df_search[["name", "brand", "category", "price", "unit", "promotion", "in_stock"]],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.warning("No products found matching your search.")

# ── Footer ────────────────────────────────────────────────────────────────────

st.markdown("---")
st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Data refreshes every 5 minutes")