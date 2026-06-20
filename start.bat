@echo off
echo.
echo  DeepGaze UI ^| Starting...
echo  Backend http://localhost:8000
echo  Frontend http://localhost:5173
echo.

start "DeepGaze Backend" cmd /k "python -m app.backend.main"
timeout /t 2 /nobreak >nul
start "DeepGaze Frontend" cmd /k "cd app\frontend && npm run dev"

echo  [Done] Open your browser shortly at: http://localhost:5173
pause
