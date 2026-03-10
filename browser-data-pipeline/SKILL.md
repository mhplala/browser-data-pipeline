---
name: browser-data-pipeline
description: Use when scraping data from dynamic JS-rendered web platforms (React, Next.js, SPA) where traditional HTTP requests return empty HTML. Covers browser DOM scraping via Chrome automation, localStorage accumulation across pages, local HTTP server bridge for browser-to-filesystem transfer, GraphQL API reverse engineering, data enrichment pipelines, and Plotly interactive dashboard generation.
---

# Browser Data Pipeline

## Overview

**End-to-end technique for extracting data from modern JS-rendered web platforms** where traditional HTTP scraping fails. Combines browser automation (Chrome MCP), localStorage persistence, local HTTP server bridge, GraphQL API enrichment, and automated Plotly analysis.

**Core insight:** Modern platforms (Whatnot, Shopify Live, TikTok Shop, etc.) render data client-side via React/Next.js. The only reliable scraping approach is to **use the browser itself as the scraping engine**, then bridge data to the filesystem for enrichment and analysis.

## When to Use

- Target site uses React/Next.js/SPA — HTTP GET returns skeleton HTML with no data
- Need to scrape data across multiple pages/categories on a dynamic site
- Need to combine browser-visible data with API-enriched details
- Building a data pipeline: scrape → enrich → analyze → visualize
- Platform has GraphQL API accessible via DevTools Network tab

**When NOT to use:**
- Static HTML sites — use `requests` + `BeautifulSoup` directly
- Sites with public REST APIs — call APIs directly
- Single-page data extraction — just use `execute_javascript` once

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Phase 1: Browser DOM Scraping (Chrome MCP)             │
│  ┌──────────┐  navigate   ┌──────────┐  JS extract      │
│  │ Category │ ──────────→ │ Page DOM │ ───────────→ localStorage │
│  │  List    │   loop      │          │               │
│  └──────────┘             └──────────┘               │
├─────────────────────────────────────────────────────────┤
│  Phase 2: Data Transfer (HTTP Bridge)                   │
│  ┌──────────┐  POST       ┌──────────┐               │
│  │ Browser  │ ──────────→ │ Python   │ → JSON file    │
│  │ fetch()  │  localhost   │ HTTPServer│               │
│  └──────────┘             └──────────┘               │
├─────────────────────────────────────────────────────────┤
│  Phase 3: API Enrichment (GraphQL/REST)                 │
│  ┌──────────┐  query      ┌──────────┐               │
│  │ Raw JSON │ ──────────→ │ GraphQL  │ → Enriched CSV │
│  │ (users)  │   batch     │ API      │    + JSON      │
│  └──────────┘             └──────────┘               │
├─────────────────────────────────────────────────────────┤
│  Phase 4: Analysis & Visualization (Plotly)             │
│  ┌──────────┐  pandas     ┌──────────┐               │
│  │ Enriched │ ──────────→ │ Plotly   │ → HTML Report  │
│  │ CSV/JSON │  analysis   │ Dashboard│               │
│  └──────────┘             └──────────┘               │
└─────────────────────────────────────────────────────────┘
```

## Phase 1: Browser DOM Scraping

### Why browser scraping?

Modern platforms load data via client-side JS after initial HTML render. HTTP requests only get:
```html
<div id="__next"></div>  <!-- Empty React root -->
<script src="/_next/static/chunks/..."></script>
```

### Pattern: localStorage accumulation

**Key technique:** Store scraped data in `localStorage` so it persists across page navigations.

```javascript
// 1. Extract data from current page DOM
const items = document.querySelectorAll('[data-testid="stream-card"]');
const records = Array.from(items).map(el => ({
  username: el.querySelector('.username')?.textContent?.trim(),
  viewers: parseInt(el.querySelector('.viewer-count')?.textContent) || 0,
  title: el.querySelector('.title')?.textContent?.trim(),
  category: 'current_category',
}));

// 2. Merge with existing localStorage data
const existing = JSON.parse(localStorage.getItem('scrape_data') || '[]');
const merged = [...existing, ...records];
localStorage.setItem('scrape_data', JSON.stringify(merged));
console.log(`Stored ${merged.length} total records`);
```

### Multi-category crawling loop

```
For each category URL:
  1. navigate(url, tabId)
  2. wait 3-5s for JS render
  3. execute_javascript: extract DOM → append to localStorage
  4. Read count from localStorage to verify
```

**Important:** Always wait for dynamic content to load. Use `setTimeout` or check for specific DOM elements before extracting.

### Tips
- Use `document.querySelectorAll()` with platform-specific selectors
- Inspect React DevTools or DOM structure to find data-rich elements
- Check `__NEXT_DATA__` script tag — Next.js apps often embed initial data there
- Some platforms embed data in `window.__APOLLO_STATE__` or similar globals
- Always deduplicate by unique key (username, ID) keeping highest-value record

## Phase 2: HTTP Bridge (Browser → Filesystem)

### The Problem

Browser JavaScript cannot directly write files to disk. `execute_javascript` returns data as strings, but large datasets (50KB+) get truncated.

### Solution: Local HTTP Server Bridge

Start a Python HTTP server that accepts POST requests, then use `fetch()` from the browser to send data.

**See `http-bridge-server.py` in this skill directory for the reusable server script.**

Quick usage:
```bash
# Terminal: Start server
python3 http-bridge-server.py --port 18234 --output /tmp/scraper/data.json &

# Browser: POST data
fetch('http://localhost:18234/save', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: localStorage.getItem('scrape_data')
}).then(r => r.json()).then(d => console.log('Saved:', d));
```

### Key details
- Server MUST include CORS headers (`Access-Control-Allow-Origin: *`)
- Handle OPTIONS preflight requests
- Use port > 10000 to avoid conflicts
- Kill server after data transfer completes
- Verify file size matches expected data volume

## Phase 3: GraphQL API Enrichment

### Discovering GraphQL endpoints

1. Open DevTools → Network tab → filter by `graphql`
2. Browse the site normally — observe query names and schemas
3. Most GraphQL APIs on e-commerce platforms allow unauthenticated reads for public profiles

### Pattern: Batch enrichment

```python
import requests, json, time

GQL_URL = "https://api.example.com/graphql/"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://www.example.com",
    # Copy headers from DevTools Network tab
}

def get_user(username):
    query = """query GetUser($username: String) {
        getUser(username: $username) {
            id followerCount soldCount
            sellerRating { overall numReviews }
        }
    }"""
    resp = requests.post(GQL_URL, json={
        "operationName": "GetUser",
        "query": query,
        "variables": {"username": username},
    }, headers=HEADERS, timeout=30)
    return resp.json().get("data", {}).get("getUser", {})

# Batch with rate limiting
for i, username in enumerate(usernames):
    details = get_user(username)
    # merge with raw data...
    time.sleep(0.25)  # Rate limit: 4 req/sec
```

### Tips
- Copy exact headers from browser DevTools (especially custom X-* headers)
- Rate limit to 2-4 requests/second to avoid blocks
- Save raw API responses separately for debugging
- Not all fields require authentication — test with minimal headers first

## Phase 4: Analysis & Visualization

### Plotly interactive dashboard pattern

Generate a self-contained HTML file with embedded Plotly charts:

```python
import plotly.graph_objects as go
from plotly.subplots import make_subplots

charts_html = []

def save_chart(fig, name):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    charts_html.append(fig.to_html(full_html=False, include_plotlyjs=False))

# Generate charts... then assemble HTML:
html = f"""<!DOCTYPE html>
<html>
<head>
<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
</head>
<body>
{''.join(f'<div class="chart">{c}</div>' for c in charts_html)}
</body>
</html>"""
```

### Recommended chart types for platform analysis
| Analysis Goal | Chart Type |
|---|---|
| Category comparison | Dual-axis bar + line |
| Top N ranking | Horizontal bar chart |
| Correlation (followers vs viewers) | Scatter/bubble plot (log scale) |
| Distribution (viewer counts) | Histogram + cumulative Pareto |
| Composition (seller tiers) | Donut/pie chart |
| Category landscape | Treemap |
| Power dynamics | Scatter with text labels |

### Key metrics to compute
- **Gini coefficient** — measure concentration/inequality
- **Pareto ratio** — what % of sellers drive 80% of viewers
- **Conversion rate** — viewers / followers per tier
- **Tag effectiveness** — avg viewers by tag presence
- **Category efficiency** — sales per follower ratio

## Quick Reference

| Step | Tool | Key Command |
|---|---|---|
| Navigate categories | Chrome MCP | `navigate(url, tabId)` |
| Extract DOM data | Chrome MCP | `execute_javascript(code, tabId)` |
| Persist across pages | Browser JS | `localStorage.setItem(key, json)` |
| Transfer to filesystem | HTTP bridge | Python `HTTPServer` + browser `fetch()` |
| Enrich via API | Python | `requests.post(gql_url, json=payload)` |
| Analyze data | Python | `pandas` + `plotly` |
| Export report | Python | Self-contained HTML with Plotly CDN |

## Common Mistakes

| Mistake | Fix |
|---|---|
| HTTP scraping React sites | Use browser automation, not requests |
| Data lost on page navigation | Store in localStorage, not JS variables |
| Truncated large data in execute_javascript | Use HTTP bridge server instead |
| API rate limiting / blocks | Add 0.25-0.5s delay between requests |
| Missing CORS headers on bridge server | Must return `Access-Control-Allow-*` headers |
| Forgetting OPTIONS preflight | Handle both OPTIONS and POST methods |
| Not deduplicating across categories | Deduplicate by unique key, keep best record |
| Hard-coding selectors | Inspect DOM first, selectors change across updates |
| Skipping `__NEXT_DATA__` check | Always check — may contain all data without DOM parsing |

## Environment Setup

```bash
# Create venv with required packages
python3 -m venv venv && source venv/bin/activate
pip install requests pandas plotly kaleido
```

## Real-World Example: Whatnot

Full pipeline was validated on Whatnot.com (React/Next.js live commerce platform):
- **30 categories** crawled via browser navigation
- **366 live streams** extracted from DOM → localStorage
- **364 sellers** enriched via unauthenticated GraphQL `getUser` query
- **12 interactive Plotly charts** in dark-themed HTML dashboard
- **Key finding:** "$1 Starts" tag gives 2.7x more viewers; top 10% sellers control 51% of viewers

See supporting files in this directory for reusable templates.
