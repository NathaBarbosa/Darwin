<# 
.SYNOPSIS
    Runs Darwin AI Orchestrator TUI with Orange Tabby Cat
.DESCRIPTION
    Activates virtual environment and launches Darwin TUI with provided arguments.
#>

Write-Host ""
Write-Host "================================================================"
Write-Host "  Darwin AI Orchestrator - Orange Tabby Cat Edition"
Write-Host "================================================================"
Write-Host ""

# Check if virtual environment exists
$venvPath = Join-Path $PSScriptRoot ".venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvPath)) {
    Write-Error "Virtual environment not found. Run install_and_run.bat first."
    Read-Host "Press Enter to exit"
    exit 1
}

# Activate virtual environment
& $venvPath

# Check if darwin-tui is available
if (-not (Get-Command darwin-tui -ErrorAction SilentlyContinue)) {
    Write-Error "Darwin TUI not found. Run install_and_run.bat first."
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "================================================================"
Write-Host "  Starting Darwin TUI - Orange Tabby Cat Edition"
Write-Host "================================================================"
Write-Host ""
Write-Host "Available commands:"
Write-Host "  darwin-tui chat `"Your question`"     - Quick chat mode"
Write-Host "  darwin-tui project `"task`"           - Full project manager"
Write-Host "  darwin-tui debate `"topic`"           - Structured debate"
Write-Host "  darwin-tui budget                     - Budget tracking"
Write-Host "  darwin-tui agents                     - Agent management"
Write-Host "  darwin-tui settings                   - Settings & themes"
Write-Host "  darwin-tui help                       - Help & shortcuts"
Write-Host "  darwin-tui cat                        - Cat animation demo"
Write-Host "  darwin-tui --help                     - Show all options"
Write-Host ""
Write-Host "Press Ctrl+C to quit | Ctrl+1-5 to switch screens | F1 for help"
Write-Host ""
Write-Host "Starting Darwin TUI..."
Write-Host ""

# Run with all passed arguments
$argsArray = @($args)
darwin-tui @argsArray