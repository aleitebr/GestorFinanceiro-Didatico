@echo off
cd /d "%~dp0"
python gestor_financeiro_didatico.py
if errorlevel 1 (
  echo.
  echo Nao foi possivel iniciar. Confirme se o Python esta instalado e no PATH.
  pause
)
