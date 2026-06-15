#!/usr/bin/env bash
# Bring up the full StockSense TW stack locally for a demo.
# Prereqs: Docker running, conda env `stocksense` created & activated.
#   conda env create -f environment.yml && conda activate stocksense
#
# This launches infra, ingests the offline sample data, starts both stream
# consumers, the API, and the Streamlit UI. Ctrl-C stops the foreground UI;
# background processes are cleaned up on exit.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> Starting infrastructure (Redpanda + Postgres)..."
docker compose up -d

echo "==> Waiting for Postgres to be healthy..."
until docker compose exec -T postgres pg_isready -U stocksense -d stocksense >/dev/null 2>&1; do
  sleep 1
done
echo "    Postgres ready."

echo "==> Waiting for Redpanda to be healthy..."
sleep 5

pids=()
cleanup() {
  echo "==> Shutting down background processes..."
  for pid in "${pids[@]:-}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT

echo "==> Starting stream consumers..."
stocksense-metrics-consumer &
pids+=($!)
stocksense-sentiment-consumer &
pids+=($!)
sleep 2

echo "==> Ingesting offline sample data..."
stocksense-ingest --sample
sleep 3

echo "==> Building the refined signal layer (cross-sectional ranks, momentum, ...)..."
stocksense-build-features

echo "==> (Optional) seeding demo sentiment so the premium tab has data..."
python scripts/seed_demo_sentiment.py --per-stock 25 || true

echo "==> Starting API on :8000 ..."
stocksense-api &
pids+=($!)
sleep 3

echo "==> Starting Streamlit UI on :8501 ..."
echo "    API docs:  http://localhost:8000/docs"
echo "    UI:        http://localhost:8501"
echo "    Redpanda console: http://localhost:8080"
streamlit run src/stocksense/ui/app.py
