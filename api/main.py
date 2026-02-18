from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import mysql.connector
import os
from datetime import datetime, timedelta
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Morrisons Analytics API",
    description="REST API for Morrisons FMCG product analytics",
    version="1.0.0"
)

# Enable CORS so frontend can call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Database Connection ───────────────────────────────────────────────────────

def get_db():
    """Get MySQL database connection."""
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "mysql-service"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root_password"),
        database=os.getenv("DB_NAME", "morrisons_db")
    )

# ── Health Check ──────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "ok", "message": "Morrisons Analytics API"}

@app.get("/health")
def health_check():
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Database unavailable")

# ── Products Endpoints ────────────────────────────────────────────────────────

@app.get("/api/products")
def get_products(
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    on_promotion: Optional[bool] = None,
    limit: int = Query(100, le=500)
):
    """Get products with optional filters."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    query = "SELECT * FROM products WHERE 1=1"
    params = []
    
    if category:
        query += " AND category = %s"
        params.append(category)
    
    if min_price is not None:
        query += " AND price >= %s"
        params.append(min_price)
    
    if max_price is not None:
        query += " AND price <= %s"
        params.append(max_price)
    
    if on_promotion is not None:
        if on_promotion:
            query += " AND promotion IS NOT NULL"
        else:
            query += " AND promotion IS NULL"
    
    query += f" ORDER BY scraped_at DESC LIMIT {limit}"
    
    cursor.execute(query, params)
    products = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"count": len(products), "products": products}

@app.get("/api/products/search")
def search_products(q: str, limit: int = 50):
    """Search products by name or brand."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT * FROM products 
        WHERE name LIKE %s OR brand LIKE %s
        ORDER BY name
        LIMIT %s
    """
    search_term = f"%{q}%"
    cursor.execute(query, (search_term, search_term, limit))
    products = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"count": len(products), "products": products}

# ── Analytics Endpoints ───────────────────────────────────────────────────────

@app.get("/api/analytics/summary")
def get_summary():
    """Get high-level summary statistics."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            COUNT(*) as total_products,
            COUNT(DISTINCT category) as total_categories,
            COUNT(DISTINCT brand) as total_brands,
            AVG(price) as avg_price,
            MIN(price) as min_price,
            MAX(price) as max_price,
            COUNT(CASE WHEN promotion IS NOT NULL THEN 1 END) as products_on_promotion,
            AVG(CASE WHEN promotion IS NOT NULL THEN discount_pct END) as avg_discount
        FROM products
    """)
    summary = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    return summary

@app.get("/api/analytics/by-category")
def get_by_category():
    """Get product count and avg price by category."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            category,
            COUNT(*) as product_count,
            AVG(price) as avg_price,
            MIN(price) as min_price,
            MAX(price) as max_price,
            COUNT(CASE WHEN promotion IS NOT NULL THEN 1 END) as promotions
        FROM products
        GROUP BY category
        ORDER BY product_count DESC
    """)
    categories = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"categories": categories}

@app.get("/api/analytics/price-distribution")
def get_price_distribution():
    """Get products grouped by price ranges."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            CASE 
                WHEN price < 1 THEN 'Under £1'
                WHEN price < 2 THEN '£1-£2'
                WHEN price < 5 THEN '£2-£5'
                WHEN price < 10 THEN '£5-£10'
                ELSE 'Over £10'
            END as price_range,
            COUNT(*) as count
        FROM products
        GROUP BY price_range
        ORDER BY MIN(price)
    """)
    distribution = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"distribution": distribution}

@app.get("/api/analytics/top-brands")
def get_top_brands(limit: int = 10):
    """Get brands with most products."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            brand,
            COUNT(*) as product_count,
            AVG(price) as avg_price,
            COUNT(CASE WHEN promotion IS NOT NULL THEN 1 END) as promotions
        FROM products
        GROUP BY brand
        ORDER BY product_count DESC
        LIMIT %s
    """, (limit,))
    brands = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"brands": brands}

@app.get("/api/analytics/promotions")
def get_promotions():
    """Get all products currently on promotion."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            name,
            brand,
            category,
            price,
            mrp,
            discount_pct,
            promotion
        FROM products
        WHERE promotion IS NOT NULL
        ORDER BY discount_pct DESC
    """)
    promotions = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"count": len(promotions), "promotions": promotions}

@app.get("/api/analytics/best-deals")
def get_best_deals(limit: int = 20):
    """Get products with highest discounts."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            name,
            brand,
            category,
            price,
            mrp,
            discount_pct,
            promotion
        FROM products
        WHERE discount_pct IS NOT NULL AND discount_pct > 0
        ORDER BY discount_pct DESC
        LIMIT %s
    """, (limit,))
    deals = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return {"deals": deals}

# ── AI Insights Endpoint ──────────────────────────────────────────────────────

@app.get("/api/insights")
def get_insights():
    """Generate AI-powered insights from the data."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    # Gather interesting stats
    cursor.execute("""
        SELECT 
            COUNT(*) as total_products,
            AVG(price) as avg_price,
            COUNT(CASE WHEN promotion IS NOT NULL THEN 1 END) as promo_count,
            AVG(CASE WHEN promotion IS NOT NULL THEN discount_pct END) as avg_discount
        FROM products
    """)
    stats = cursor.fetchone()
    
    cursor.execute("""
        SELECT category, COUNT(*) as count
        FROM products
        GROUP BY category
        ORDER BY count DESC
        LIMIT 3
    """)
    top_categories = cursor.fetchall()
    
    cursor.execute("""
        SELECT category, AVG(discount_pct) as avg_discount
        FROM products
        WHERE promotion IS NOT NULL
        GROUP BY category
        ORDER BY avg_discount DESC
        LIMIT 3
    """)
    best_discount_categories = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    # Generate rule-based insights (no AI API needed)
    insights = []
    
    # Insight 1: Product coverage
    insights.append({
        "title": "Product Coverage",
        "text": f"Currently tracking {stats['total_products']} products across {len(top_categories)} categories.",
        "type": "info"
    })
    
    # Insight 2: Average price
    avg_price = stats['avg_price']
    insights.append({
        "title": "Average Price Point",
        "text": f"The average product price is £{avg_price:.2f}. This helps identify budget-friendly shopping opportunities.",
        "type": "info"
    })
    
    # Insight 3: Promotions
    promo_percentage = (stats['promo_count'] / stats['total_products']) * 100 if stats['total_products'] > 0 else 0
    avg_discount = stats['avg_discount'] or 0
    insights.append({
        "title": "Promotion Activity",
        "text": f"{promo_percentage:.1f}% of products are currently on promotion with an average discount of {avg_discount:.1f}%.",
        "type": "success" if promo_percentage > 20 else "info"
    })
    
    # Insight 4: Best discount categories
    if best_discount_categories:
        best_cat = best_discount_categories[0]
        insights.append({
            "title": "Best Discounts",
            "text": f"{best_cat['category']} has the highest average discount at {best_cat['avg_discount']:.1f}%.",
            "type": "success"
        })
    
    # Insight 5: Shopping recommendation
    if avg_discount > 15:
        insights.append({
            "title": "Shopping Recommendation",
            "text": "Great time to shop! Average discounts are above 15%. Focus on promoted items for best savings.",
            "type": "success"
        })
    elif promo_percentage < 10:
        insights.append({
            "title": "Shopping Recommendation",
            "text": "Few promotions available currently. Consider waiting for better deals or focus on everyday essentials.",
            "type": "warning"
        })
    
    return {"insights": insights, "generated_at": datetime.utcnow().isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)