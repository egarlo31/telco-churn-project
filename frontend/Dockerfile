# React SPA served by an unprivileged Nginx
#
# Build context: repository root, so the verified model artifacts can be
# served read-only next to the application.
#   docker build -f frontend/Dockerfile -t telco-churn/frontend .

FROM node:22-alpine AS build

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./

# Verified metrics, threshold and SHAP importance (read-only in the browser).
COPY artifacts/decision_threshold.json \
     artifacts/evaluation_metrics.json \
     artifacts/calibration_selection.json \
     artifacts/shap_global_importance.csv \
     ./public/model-info/

RUN npm run build


FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
