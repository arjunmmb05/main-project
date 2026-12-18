@echo off
echo ============================================================
echo Launching IVA-Guard System (Backend + Frontend)
echo ============================================================
start "IVA-Guard Backend (Port 8000)" cmd /k "cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
timeout /t 3 /nobreak >nul
start "IVA-Guard Frontend (Port 5173)" cmd /k "cd frontend && npm run dev -- --host"
echo.
echo Both servers are launching in separate windows:
echo - Backend:  http://localhost:8000 (API Docs: http://localhost:8000/docs)
echo - Frontend: http://localhost:5173
echo ============================================================
