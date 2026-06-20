@echo off
echo.
echo  DeepGaze UI ^| 啟動中...
echo  後端 http://localhost:8000
echo  前端 http://localhost:5173
echo.

start "DeepGaze Backend" cmd /k "python -m app.backend.main"
timeout /t 2 /nobreak >nul
start "DeepGaze Frontend" cmd /k "cd app\frontend && npm run dev"

echo  [完成] 請稍候片刻後開啟瀏覽器：http://localhost:5173
pause
