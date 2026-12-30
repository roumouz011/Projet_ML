@echo off
REM Lance l'application : cree l'environnement Python au premier lancement, puis demarre l'API.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Premier lancement : creation de l'environnement Python...
    python -m venv .venv || goto :erreur
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :erreur
)
REM Ouvre le navigateur 3 secondes plus tard, le temps que le serveur demarre
start "" /b cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5050"
.venv\Scripts\python.exe api\app.py
goto :eof

:erreur
echo.
echo Echec de l'installation. Verifiez que Python 3.12 est installe et ajoute au PATH.
pause
