@echo off
echo ============================================================
echo Starting IVA-Guard Institutional Control Room Frontend
echo Port: 5173
echo ============================================================
cd frontend
npm run dev -- --host
pause
