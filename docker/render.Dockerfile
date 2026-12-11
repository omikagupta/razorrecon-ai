FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN VITE_API_BASE_URL=/api/v1 npm run build

FROM python:3.12-slim
WORKDIR /app
ENV APP_ENV=production PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates nginx tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 razor && useradd -u 10001 -g razor -M razor
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /build/dist /usr/share/nginx/html
COPY docker/private/nginx.conf docker/private/proxy.conf /app/edge/
COPY docker/render/run.py /app/run.py
USER 10001:10001
EXPOSE 10000
ENTRYPOINT ["tini", "--", "python", "/app/run.py"]
