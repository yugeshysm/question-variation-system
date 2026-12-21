@echo off
setlocal
cd /d "%~dp0" || goto failed
set "site=http://127.0.0.1:4173"
set "api=http://127.0.0.1:8000"
echo Starting VOID WALKER on this laptop...
docker info >nul 2>&1 || start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
for /L %%i in (1,1,60) do (
  docker info >nul 2>&1 && goto dockerready
  timeout /t 2 /nobreak >nul
)
echo Docker Desktop did not start.
goto failed
:dockerready
docker start question_variation_postgres || goto failed
curl.exe -fs --max-time 3 http://127.0.0.1:11434/api/tags >nul || start "VOID WALKER - Ollama" /min ollama.exe serve
curl.exe -fs --max-time 3 "%api%/api/v1/health" >nul || start "VOID WALKER - API" /min ".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
cd frontend || goto failed
if not exist dist\index.html (
  call npm.cmd run build || goto failed
)
curl.exe -fs --max-time 3 "%site%/" >nul || start "VOID WALKER - Dashboard" /min node.exe node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4173 --strictPort
for /L %%i in (1,1,45) do (
  curl.exe -fs --max-time 5 "%site%/api/v1/ready" | findstr /i "ready" >nul && goto ready
  timeout /t 2 /nobreak >nul
)
echo Check Docker Desktop, Ollama and the API window.
goto failed
:ready
echo VOID WALKER is ready at %site%
if /i "%~1"=="--check" exit /b 0
start "" "%site%/#dashboard"
exit /b 0
:failed
echo Startup failed. Review the messages above.
pause
exit /b 1
