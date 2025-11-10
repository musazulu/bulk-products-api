# Bulk Product Upload API

A Django + Celery + Redis system to bulk-upload products via CSV.

## Features
- Upload CSV with `sku`, `name`, `price`, `stock_count`, `is_active`
- Async processing via Celery
- Track task status and errors
- Handles create/update automatically

## Setup

### 1. Build & Run
```bash
docker compose up --build