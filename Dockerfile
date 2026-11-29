# ==============================================================================
# Multi-stage Production Dockerfile for InsightIQ (Render / Cloud Hosting)
# Builds Vite Frontend + Runs Python FastAPI Backend serving SPA on $PORT
# ==============================================================================

# Stage 1: Build Frontend Assets
FROM node:20-alpine AS frontend-builder
WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .
RUN npm run build

# Stage 2: Python Backend Runtime
FROM python:3.11-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=10000

# Install minimal build tools for python packages if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application code
COPY backend/ ./backend/
COPY insightiq.db* ./

# Copy compiled frontend from Stage 1 into /app/dist
COPY --from=frontend-builder /app/dist ./dist

# Create upload and export runtime directories
RUN mkdir -p /app/backend/uploads /app/exports

EXPOSE 10000

# Start server: binds to $PORT dynamically assigned by Render or defaults to 10000
CMD ["sh", "-c", "gunicorn -w 2 -k uvicorn.workers.UvicornWorker backend.main:app -b 0.0.0.0:${PORT:-10000} --timeout 120"]
