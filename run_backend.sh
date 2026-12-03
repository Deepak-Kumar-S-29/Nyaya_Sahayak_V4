#!/bin/bash
# Nyaya Sahayak V4 — run the FastAPI backend (Linux / Mac)
cd "$(dirname "$0")/backend"
python3 -m pip install -r ../requirements.txt
python3 -m uvicorn main:app --host 127.0.0.1 --port 8000
