@echo off
REM Nyaya Sahayak V4 — run the FastAPI backend (Windows)
cd /d %~dp0backend
python -m pip install -r ..\requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
