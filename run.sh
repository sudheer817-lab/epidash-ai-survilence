#!/usr/bin/env bash
# Starts the FastAPI backend (port 8000) and Streamlit frontend (port 8501).
set -e
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a
(cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000) &
API_PID=$!
trap "kill $API_PID" EXIT
sleep 3
cd frontend && streamlit run app.py --server.port 8501
