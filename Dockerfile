FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
ARG VITE_REPOSITORY_URL
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=5000 OPENBLAS_NUM_THREADS=1
WORKDIR /srv/healthanalytics
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
ENV MPLCONFIGDIR=/tmp/matplotlib
RUN mkdir -p /srv/storage && chown 10001:10001 /srv/storage
COPY app.py serve.py private.py manage.py alembic.ini ./
COPY backend/*.py ./backend/
COPY migrations/ ./migrations/
COPY analytics/*.py ./analytics/
COPY data/healthcare_data.csv ./data/
COPY --from=frontend /build/dist ./frontend/dist
USER 10001:10001
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=8s --start-period=40s --retries=3 CMD ["python", "-c", "import os,urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:'+os.environ['PORT']+'/api/health', headers={'Host':os.getenv('HA_PUBLIC_HOST','127.0.0.1')}),timeout=5).close()"]
CMD ["python", "serve.py"]
