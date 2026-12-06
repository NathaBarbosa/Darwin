@echo off
chcp 65001 >nul
title Darwin AI Orchestrator - Auto Installer & Launcher

echo.
echo ================================================================
echo  Darwin AI Orchestrator - Orange Tabby Cat Edition
echo  Automatic Installer & Launcher
echo ================================================================
echo.

REM Check if Python is installed
echo [1/6] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ERROR: Python not found!
    echo Please install Python 3.11+ from https://python.org
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)
echo Python found: 
python --version

REM Check pip
echo.
echo [2/6] Checking pip...
python -m pip --version >nul 2>&1
if errorlevel 1 (
    echo Installing pip...
    python -m ensurepip --upgrade
)

REM Create virtual environment
echo.
echo [3/6] Creating virtual environment...
if not exist .venv (
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
    echo Virtual environment created.
) else (
    echo Virtual environment already exists.
)

REM Activate virtual environment and install dependencies
echo.
echo [4/6] Installing dependencies...
call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing Darwin with TUI extras...
pip install -e .[tui]
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

REM Setup config file
echo.
echo [5/6] Setting up configuration...
if not exist config\agents.yaml (
    if exist config\agents.yaml.example (
        copy config\agents.yaml.example config\agents.yaml
        echo Created config\agents.yaml from example.
        echo.
        echo IMPORTANT: Edit config\agents.yaml and add your API keys!
        echo You need at least one API key (GROQ, OpenRouter, NVIDIA, etc.)
    ) else (
        echo WARNING: No config\agents.yaml.example found!
    )
) else (
    echo Configuration file already exists.
)

REM Offer to edit config
echo.
echo Do you want to edit config\agents.yaml now to add your API keys? (Y/N)
choice /C YN /N /M "Edit config now?"
if errorlevel 2 (
    echo Skipping config edit. You can edit config\agents.yaml later.
) else (
    notepad config\agents.yaml
)

REM Run Darwin TUI
echo.
echo [6/6] Launching Darwin TUI...
echo.
echo ================================================================
echo  Starting Darwin TUI - Orange Cat Edition
echo ================================================================
echo.
echo Available commands:
echo   darwin-tui chat "Your question"     - Quick chat mode
echo   darwin-tui project "task"           - Full project manager
echo   darwin-tui debate "topic"           - Structured debate
echo   darwin-tui budget                   - Budget tracking
echo   darwin-tui agents                   - Agent management
echo   darwin-tui settings                 - Settings & themes
echo   darwin-tui help                     - Help & shortcuts
echo   darwin-tui cat                      - Cat animation demo
echo   darwin-tui --help                   - Show all options
echo.
echo Press Ctrl+C to quit | Ctrl+1-5 to switch screens | F1 for help
echo.
echo Starting Darwin TUI...
echo.

darwin-tui %*

echo.
echo Darwin TUI exited.
pause