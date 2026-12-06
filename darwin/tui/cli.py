"""
Darwin TUI - CLI Entry Point
"""

from __future__ import annotations

import argparse
import sys
import os
from pathlib import Path

# Add parent directory to path for darwin imports
sys.path.insert(0, str(Path(__file__).parent.parent))

def main():
    parser = argparse.ArgumentParser(
        prog="darwin-tui",
        description="Darwin AI Orchestrator - Terminal UI with Orange Tabby Cat",
    )
    
    parser.add_argument(
        "mode",
        nargs="?",
        choices=["chat", "project", "debate", "budget", "agents", "settings", "help", "cat"],
        default="chat",
        help="Mode to start in (default: chat)"
    )
    
    parser.add_argument(
        "task",
        nargs="*",
        help="Task description (for chat/project/debate modes)"
    )
    
    parser.add_argument(
        "-c", "--config",
        default="config/agents.yaml",
        help="Path to agents.yaml config file"
    )
    
    parser.add_argument(
        "--theme",
        default="default",
        choices=[
            "default", "dracula", "nord", 
            "catppuccin-mocha", "catppuccin-latte",
            "solarized-dark", "high-contrast"
        ],
        help="Color theme"
    )
    
    parser.add_argument(
        "--cat-size",
        choices=["small", "large"],
        default="small",
        help="Cat sprite size"
    )
    
    parser.add_argument(
        "--no-cat",
        action="store_true",
        help="Disable cat animation"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose logging"
    )
    
    args = parser.parse_args()
    
    # Setup logging
    import logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    
    # Load environment variables
    env_path = Path.cwd() / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())
    
    # Run TUI
    try:
        from darwin.tui.app import main as tui_main, cat_demo
        
        if args.mode == "cat":
            import asyncio
            asyncio.run(cat_demo())
        else:
            # Set environment for theme
            os.environ["DARWIN_TUI_THEME"] = args.theme
            os.environ["DARWIN_CAT_SIZE"] = args.cat_size
            os.environ["DARWIN_NO_CAT"] = "1" if args.no_cat else "0"
            
            # Run main TUI
            from darwin.tui.app import DarwinTUI
            from darwin.orchestrator.graph import build_darwin
            
            darwin = build_darwin(args.config)
            task = " ".join(args.task) if args.task else ""
            app = DarwinTUI(darwin_orchestrator=darwin, initial_task=task)
            app.run()
            
    except KeyboardInterrupt:
        print("\nGoodbye! 🐱")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()