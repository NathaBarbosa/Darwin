@echo off
chcp 65001 >nul
title Darwin AI Orchestrator - Orange Tabby Cat Edition

@echo off
echo.
echo ================================================================
echo  Darwin AI Orchestrator - Orange Cat Edition
echo ================================================================
echo.

REM Activate virtual environment
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else (
    echo Virtual environment not found. Run install_and_run.bat first.
    pause
    exit /b 1
)

REM Check if darwin-tui is available
where darwin-tui >nul 2>&1
if errorlevel 1 (
    echo Darwin TUI not found. Run install_and_run.bat first.
    pause
    exit /b 1
)

echo Starting Darwin TUI...
echo.

darwin-tui %*