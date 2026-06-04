@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ===========================================================
echo            MediAssist  -  setup ^& launch
echo ===========================================================
echo.

REM --- 1) Pick the best available Python -----------------------------------
REM Prefer 3.12 / 3.11 / 3.13 (best wheel support); fall back to whatever
REM "python" points at. The py launcher ships with python.org installers.
set "PYCMD="
if not defined PYCMD ( py -3.12 --version >nul 2>nul && set "PYCMD=py -3.12" )
if not defined PYCMD ( py -3.11 --version >nul 2>nul && set "PYCMD=py -3.11" )
if not defined PYCMD ( py -3.13 --version >nul 2>nul && set "PYCMD=py -3.13" )
if not defined PYCMD ( py -3   --version >nul 2>nul && set "PYCMD=py -3" )
if not defined PYCMD ( python --version >nul 2>nul && set "PYCMD=python" )

if not defined PYCMD (
  echo [ERROR] Python was not found on this PC.
  echo.
  echo   1. Install Python 3.12 from: https://www.python.org/downloads/
  echo   2. During setup, TICK the box "Add python.exe to PATH".
  echo   3. Re-run this start.bat.
  echo.
  pause
  exit /b 1
)
echo [setup] Using Python: %PYCMD%
%PYCMD% --version
echo.

REM --- 2) Self-heal a stale .venv (e.g. copied from another PC) -------------
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" --version >nul 2>nul
  if errorlevel 1 (
    echo [setup] Existing .venv is broken ^(from another PC^). Recreating...
    rmdir /s /q .venv
  )
)

REM --- 3) Create venv if missing -------------------------------------------
if not exist ".venv\Scripts\python.exe" (
  echo [setup] Creating virtual environment .venv ...
  %PYCMD% -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Could not create the virtual environment.
  echo         Your "python" may be the Microsoft Store stub.
  echo         Install real Python from https://www.python.org/downloads/
  echo         and tick "Add python.exe to PATH", then re-run.
  pause
  exit /b 1
)

set "PY=.venv\Scripts\python.exe"

REM --- 4) Install dependencies ---------------------------------------------
echo [setup] Installing dependencies ^(first run may take a few minutes^)...
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install -r backend\requirements.txt
if errorlevel 1 (
  echo.
  echo [ERROR] Dependency install failed ^(see messages above^).
  echo         If you are on Python 3.14, install Python 3.12 instead -
  echo         some packages have no 3.14 wheels yet.
  pause
  exit /b 1
)
echo.

REM --- 5) Anthropic Claude API key (enables real AI for diagnose + chat) ---
REM Get a key at https://console.anthropic.com -> API Keys.
REM ⚠️ Don't commit this file with your real key, and don't share it.
set "ANTHROPIC_API_KEY=YOUR_API_KEY"
set "ANTHROPIC_MODEL=claude-sonnet-4-5"

REM --- 6) Launch (trains model on first run, opens browser) ----------------
echo [run] Starting MediAssist on http://127.0.0.1:8000/ ...
echo       (Close this window to stop the server.)
echo.
"%PY%" run.py --open

echo.
echo [run] Server stopped.
pause
