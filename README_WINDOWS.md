# Darwin AI Orchestrator - Windows Quick Start

## 🚀 Quick Start (Automatic)

### Option 1: Double-click to run everything automatically
**Double-click `install_and_run.bat`** - This will:
1. Check Python installation
2. Create virtual environment
3. Install all dependencies (including TUI extras)
4. Create config file from template
5. Open config in Notepad to add API keys
6. Launch Darwin TUI

### Option 2: PowerShell (better colors/support)
```powershell
.\run_darwin.ps1
```

### After first run, quick launch:
```cmd
run_darwin.bat chat "Your question"
run_darwin.bat project "Build a REST API"
run_darwin.bat debate "Should we use microservices?"
run_darwin.bat cat
```

---

## 🎮 Available Commands

| Command | Description |
|---------|-------------|
| `darwin-tui chat "question"` | Quick Q&A with code execution |
| `darwin-tui project "task"` | Full project manager workflow |
| `darwin-tui debate "topic"` | Structured debate (proponent/opponent/judge) |
| `darwin-tui budget` | Real-time budget tracking |
| `darwin-tui agents` | Agent management |
| `darwin-tui settings` | Themes, cat, keybindings |
| `darwin-tui help` | Keyboard shortcuts |
| `darwin-tui cat` | Orange tabby cat demo 🐱 |

---

## ⌨️ Keyboard Shortcuts

| Key | Action |
|-------|--------|
| `Ctrl+1` | Chat screen |
| `Ctrl+2` | Project Manager |
| `Ctrl+3` | Debate |
| `Ctrl+4` | Budget |
| `Ctrl+5` | Agents |
| `Ctrl+S` | Settings |
| `F1` / `?` | Help |
| `Ctrl+Q` | Quit |
| `Ctrl+R` | Reload config |
| `Ctrl+L` | Clear log |
| `Ctrl+C` | Toggle cat panel |
| `Ctrl+Shift+C` | Toggle cat size |
| `Y` / `N` | Approve/Reject plan |
| `Space` | Pause/Resume |
| `R` | Retry / Add round |
| `K` | Kill task / Stop debate |

---

## 🐱 Cat Controls

| Action | Key |
|--------|-----|
| Toggle cat panel | `Ctrl+C` |
| Toggle cat size | `Ctrl+Shift+C` |
| Pet cat | Click on cat |
| Auto-sleep | After 30s idle |

---

## ⚙️ Configuration

Edit `config\agents.yaml` to add your API keys:

```yaml
# Required: at least one API key
GROQ_API_KEY: "gsk_..."          # Free, fast
OPENROUTER_API_KEY: "sk-or-..."  # Free models
NVIDIA_API_KEY: "nvapi-..."      # Free NVIDIA NIM
OPENAI_API_KEY: "sk-..."         # Paid
ANTHROPIC_API_KEY: "sk-ant-..."  # Paid
```

---

## 🎨 Themes

| Theme | Command |
|-------|---------|
| Default (dark) | Built-in |
| Dracula | `--theme dracula` |
| Nord | `--theme nord` |
| Catppuccin Mocha | `--theme catppuccin-mocha` |
| Catppuccin Latte | `--theme catppuccin-latte` |
| Solarized Dark | `--theme solarized-dark` |
| High Contrast | `--theme high-contrast` |

---

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| "Python not found" | Install Python 3.11+ from python.org, check "Add to PATH" |
| "Virtual environment not found" | Run `install_and_run.bat` first |
| "Darwin TUI not found" | Run `install_and_run.bat` or `pip install -e .[tui]` |
| "API key errors" | Edit `config\agents.yaml` with valid keys |
| "Cat not showing" | Check `--no-cat` flag or `Ctrl+C` to toggle |

---

## 📚 Full Documentation

See [docs/index.md](docs/index.md) or visit: https://nathabarbosa.github.io/Darwin/

---

## 🐱 Enjoy your Orange Tabby Cat companion!

The cat will:
- 🐱 Sleep after 30s idle
- 🤔 Think when processing
- 😺 Celebrate on success
- 😿 Sad on errors
- 🧙 Wizard mode for planning
- 💗 Purr when petted (click the cat!)

---

**Darwin AI Orchestrator v2.0** - Built with ❤️ and 🐱