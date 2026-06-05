# Boss Dashboard — Render Deployment Guide

## Files
- `server.py` — Flask backend API
- `static/index.html` — Frontend Dashboard
- `requirements.txt` — Python dependencies
- `Procfile` — Startup command
- `render.yaml` — Render configuration

## Deploy to Render (Step by Step)

### Step 1: Upload to GitHub
1. Go to https://github.com
2. Create a new repository called `boss-dashboard`
3. Upload all these files

### Step 2: Deploy on Render
1. Go to https://render.com
2. Sign up / Login
3. Click "New" → "Web Service"
4. Connect your GitHub repository
5. Render will auto-detect the settings

### Step 3: Add Database
1. In Render, click "New" → "PostgreSQL"
2. Name it `boss-dashboard-db`
3. Copy the "Internal Database URL"
4. Go to your Web Service → Environment → Add variable:
   - Key: `DATABASE_URL`
   - Value: paste the database URL

### Step 4: Update bridge.py
Change BASE_URL to your new Render URL:
```python
BASE_URL = "https://boss-dashboard.onrender.com"
```

## API Endpoints
- `POST /api/stock/sync/batch` — Sync stock data
- `POST /api/sales/sync/batch` — Sync sales data  
- `POST /api/po/sync/batch` — Sync PO data
- `GET /api/stock` — Get stock data
- `GET /api/sales` — Get sales data
- `GET /api/po` — Get PO data
