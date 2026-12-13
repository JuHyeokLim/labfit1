FROM node:22-bookworm-slim AS frontend
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY src ./src
COPY public ./public
RUN npm run build

FROM postgres:17-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/requirements-embedding.txt scripts/requirements-extraction.txt ./scripts/
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r scripts/requirements-extraction.txt
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8000
COPY scripts ./scripts
COPY db ./db
COPY deploy/data ./deploy/data
COPY --from=frontend /app/dist ./dist
RUN useradd --uid 10001 --create-home labfit && mkdir -p /app/.local && chown -R labfit:labfit /app
USER labfit
EXPOSE 8000
ENTRYPOINT ["python3", "scripts/cloud-start.py"]
