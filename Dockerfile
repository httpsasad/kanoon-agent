# KanoonAgent — single-service deploy (Railway): FastAPI serves the API
# and the built React frontend from the same origin.
# Local docker-compose still uses backend/Dockerfile (API only).

# Stage 1: build the React frontend
FROM node:20-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# Stage 2: Python backend + built frontend
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY data ./data
COPY --from=frontend-build /build/dist ./frontend/dist

# Railway injects $PORT; default to 8000 for local runs.
# SQLite DB is created and seeded on startup (ephemeral is fine for demo).
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
