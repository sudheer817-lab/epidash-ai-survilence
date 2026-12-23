@echo off
cd /d %~dp0
start "EPIDASH API" cmd /k "cd backend && uvicorn app.main:app --port 8000"
timeout /t 4 >nul
cd frontend
streamlit run app.py --server.port 8501
