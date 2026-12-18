@echo off
title Signum SOL
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno Python en "%~dp0.venv". Sigue la instalacion de README.md.
    pause
    exit /b 1
)
.venv\Scripts\python.exe local_db.py && .venv\Scripts\python.exe panel.py
if errorlevel 1 pause
