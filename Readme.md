# Morrisons Analytics Dashboard

Interactive analytics dashboard for Morrisons FMCG product data with REST API backend.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Minikube Cluster                     │
│                                                         │
│  ┌──────────────┐      ┌──────────────┐               │
│  │   Scraper    │─────→│    MySQL     │               │
│  │   (Python)   │      │  (Port 3306) │               │
│  └──────────────┘      └──────┬───────┘               │
│                                │                        │
│                        ┌───────▼────────┐              │
│                        │  Analytics API │              │
│                        │    (FastAPI)   │              │
│                        │   Port 8000    │              │
│                        └───────┬────────┘              │
│                                │                        │
│                        ┌───────▼────────┐              │
│                        │   Dashboard    │              │
│                        │  (Streamlit)   │              │
│                        │   Port 8501    │              │
│                        └────────────────┘              │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
                    http://localhost:30501
```

## Features

### API Endpoints (`http://localhost:8000/docs`)

- `GET /api/products` - List products with filters
- `GET /api/products/search` - Search by name/brand
- `GET /api/analytics/summary` - High-level stats
- `GET /api/analytics/by-category` - Category breakdown
- `GET /api/analytics/price-distribution` - Price ranges
- `GET /api/analytics/top-brands` - Brand analysis
- `GET /api/analytics/promotions` - Current deals
- `GET /api/analytics/best-deals` - Highest discounts
- `GET /api/insights` - AI-generated insights

### Dashboard Features

- 📊 **Interactive Charts** - Category breakdown, price distribution, brand analysis
- 🤖 **Smart Insights** - Rule-based analytics (no AI API cost)
- 🔥 **Best Deals** - Live tracking of highest discounts
- 🔍 **Product Search** - Real-time search across all products
- 💰 **Price Filters** - Filter by price range and category
- 📈 **Promotion Tracking** - Monitor which products are on sale

## Local Testing (Docker Compose)

**Prerequisites:** Docker Desktop, existing MySQL data from scraper

```bash
# Build and start all services
docker compose up --build

# Access dashboard at:
http://localhost:8501

# Access API docs at:
http://localhost:8000/docs
```

**Note:** Uses the same MySQL volume as your existing scraper, so data is already populated.

## Production Deployment (Minikube)

### Step 1 — Build and Push Docker Images

```bash
# Build API image
cd api
docker build -t srinivasgolla/morrisons-analytics-api:latest .
docker push srinivasgolla/morrisons-analytics-api:latest

# Build Dashboard image
cd ../dashboard
docker build -t srinivasgolla/morrisons-dashboard:latest .
docker push srinivasgolla/morrisons-dashboard:latest
```

### Step 2 — Deploy to Minikube

Assuming your scraper + MySQL are already running in Minikube:

```bash
# Deploy API and Dashboard
kubectl apply -f k8s/api-deployment.yaml
kubectl apply -f k8s/dashboard-deployment.yaml

# Check status
kubectl get pods
kubectl get services
```

### Step 3 — Access the Dashboard

```bash
# Get the URL
minikube service dashboard-service --url

# Or access directly at:
# http://<minikube-ip>:30501
```

## API Usage Examples

```bash
# Get summary stats
curl http://localhost:8000/api/analytics/summary

# Search for chocolate products
curl http://localhost:8000/api/products/search?q=chocolate

# Get products under £2
curl "http://localhost:8000/api/products?max_price=2&limit=20"

# Get best deals
curl http://localhost:8000/api/analytics/best-deals?limit=10

# Get AI insights
curl http://localhost:8000/api/insights
```

## Kubernetes Architecture

```yaml
Pods:
├── mysql (from scraper setup)
├── morrisons-scraper (from scraper setup)
├── analytics-api (NEW)
└── dashboard (NEW)

Services:
├── mysql-service (ClusterIP:3306)
├── analytics-api-service (ClusterIP:8000)
└── dashboard-service (NodePort:30501)
```

## Environment Variables

### API Container
| Variable | Default | Description |
|----------|---------|-------------|
| DB_HOST | mysql-service | MySQL hostname |
| DB_PORT | 3306 | MySQL port |
| DB_USER | root | MySQL user |
| DB_PASSWORD | root_password | MySQL password |
| DB_NAME | morrisons_db | Database name |

### Dashboard Container
| Variable | Default | Description |
|----------|---------|-------------|
| API_BASE | http://analytics-api-service:8000 | API endpoint |

## Monitoring

```bash
# API logs
kubectl logs -f deployment/analytics-api

# Dashboard logs
kubectl logs -f deployment/dashboard

# API health check
curl http://localhost:8000/health
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Dashboard shows "API unavailable" | Check API pod is running: `kubectl get pods` |
| API returns 503 | MySQL not ready or wrong credentials |
| No data in dashboard | Scraper hasn't run yet — check scraper logs |
| Port 30501 not accessible | Get correct URL: `minikube service dashboard-service --url` |

## Development Workflow

1. Make changes to API or dashboard code
2. Build and push new images to Docker Hub
3. Restart deployments:
   ```bash
   kubectl rollout restart deployment/analytics-api
   kubectl rollout restart deployment/dashboard
   ```

## Adding AI-Powered Insights (Optional)

To upgrade the rule-based insights to use Groq API (free):

1. Get free API key from https://console.groq.com
2. Add to API code:
   ```python
   from groq import Groq
   client = Groq(api_key="your-key")
   ```
3. Update `/api/insights` endpoint to call Groq
4. Redeploy

## Full Pipeline

```
GitHub → Jenkins → Docker Hub
             ↓
    ┌────────┴────────┐
    │   Minikube      │
    │  ┌──────────┐   │
    │  │ Scraper  │   │
    │  └────┬─────┘   │
    │       ↓         │
    │  ┌──────────┐   │
    │  │  MySQL   │   │
    │  └────┬─────┘   │
    │       ↓         │
    │  ┌──────────┐   │
    │  │   API    │   │
    │  └────┬─────┘   │
    │       ↓         │
    │  ┌──────────┐   │
    │  │Dashboard │   │
    │  └──────────┘   │
    └─────────────────┘
```

Now you have a complete data analytics pipeline! 🚀