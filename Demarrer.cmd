@echo off
setlocal
cd /d "%~dp0"
docker compose version >nul 2>&1
if errorlevel 1 goto missing
docker info >nul 2>&1
if errorlevel 1 goto missing
docker compose up --build -d
if errorlevel 1 goto failed
docker compose ps -a
echo FinGuard - http://localhost:8088
echo Si vous avez modifie WEB_PORT dans .env, utilisez le port indique ci-dessus.
start "" http://localhost:8088
pause
exit /b 0
:missing
echo Installez ou ouvrez Docker Desktop en mode conteneurs Linux.
pause
exit /b 1
:failed
docker compose logs --tail=30
pause
exit /b 1
