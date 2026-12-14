@echo off
cd /d "%~dp0"
python train_pmu_compact.py
if errorlevel 1 (
  echo.
  echo Entrainement non effectue. Verifiez le message ci-dessus.
)
pause
