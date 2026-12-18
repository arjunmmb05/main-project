@echo off
echo ============================================================
echo Starting IVA-Guard Edge Video Analytics Backend Server
echo Port: 8000 | WebSocket: /ws/monitoring, /ws/alerts
echo ============================================================
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
pause
