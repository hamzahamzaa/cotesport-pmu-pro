@echo off
setlocal
cd /d "%~dp0"
echo.
echo ==========================================
echo CoteSport Pro - Lancement
echo ==========================================
echo.

set "PY=python"
%PY% --version >nul 2>&1
if errorlevel 1 (
    set "PY=py -3"
    %PY% --version >nul 2>&1
    if errorlevel 1 (
        echo ERREUR: Python 3 est introuvable.
        echo Installez Python 3 puis cochez "Add Python to PATH".
        pause
        exit /b 1
    )
)

echo Installation / verification des dependances...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERREUR: installation des dependances impossible.
    pause
    exit /b 1
)

echo.
echo Preparation du navigateur Playwright (premier lancement peut prendre quelques minutes)...
%PY% -m playwright install chromium
if errorlevel 1 echo AVERTISSEMENT: Chromium non installe. La synchronisation MDJS peut rester indisponible.

echo.
echo Demarrage de CoteSport Pro...
%PY% -m streamlit run app.py
if errorlevel 1 (
    echo.
    echo ERREUR: Streamlit n'a pas pu demarrer. Verifiez Python et les dependances.
    pause
    exit /b 1
)
endlocal
