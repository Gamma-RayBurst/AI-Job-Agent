@echo off
echo Starting AI Job Agent...
echo.

echo [1/3] Starting LLM server (llama.cpp)...
start "LLM Server" powershell.exe -NoExit -ExecutionPolicy Bypass -Command "E:\llama-vulkan\start-llm.ps1"

echo Waiting 8 seconds for LLM server to initialize...
timeout /t 8 /nobreak >nul

echo [2/3] Starting FastAPI backend...
start "AI Job Agent - Backend" powershell.exe -NoExit -Command "cd E:\ai-job-agent; .\venv\Scripts\Activate; python src\api\main.py"

echo Waiting 5 seconds for backend to initialize...
timeout /t 5 /nobreak >nul

echo [3/3] Starting React frontend...
start "AI Job Agent - Frontend" powershell.exe -NoExit -Command "cd E:\ai-job-agent\frontend; npm run dev"

echo.
echo All three services are starting in separate windows.
echo Once ready, open: http://localhost:5173
echo.
echo Close those 3 windows to stop everything, or just close this one and they stay running.
pause