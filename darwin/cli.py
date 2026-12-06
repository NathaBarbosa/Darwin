"""
Darwin Project v2 - Rich CLI

Provides a beautiful command-line interface with subcommands:
- darwin chat: Quick chat mode
- darwin project: Full Project Manager workflow
- darwin debate: Structured debate pattern
- darwin budget: Budget tracking
- darwin agents: Agent management
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.syntax import Syntax
from rich.markdown import Markdown

from darwin.orchestrator.graph import build_darwin, DarwinOrchestrator
from darwin.agents.registry import AgentRegistry
from darwin.budget.manager import TokenBudgetManager
from darwin.debate import create_debate_engine, quick_debate, DebateConfig
from darwin.debate.engine import DebateResult

console = Console()

# ─── Logging Setup ───

def setup_logging(config_path: str, verbose: bool = False) -> logging.Logger:
    """Setup logging with file and console handlers."""
    log_dir = Path(config_path).parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "darwin.log"

    level = logging.DEBUG if verbose else logging.INFO
    
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_path),
        ],
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    
    return logging.getLogger("darwin.cli")


# ─── Load .env ───

def load_env():
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())


# ─── Command: Chat ───

def cmd_chat(args: argparse.Namespace):
    """Interactive chat mode with Darwin."""
    from darwin.tools.tool_executor import try_execute_python, try_execute_web_search, detect_web_search_intent
    
    darwin = build_darwin(args.config)
    
    console.print(Panel.fit(
        "[bold cyan]Darwin Chat Mode[/bold cyan]\n"
        "Type your message. Commands: [bold]/exit[/bold], [bold]/budget[/bold], [bold]/agents[/bold], [bold]/reload[/bold]",
        border_style="cyan"
    ))
    
    while True:
        try:
            user_input = Prompt.ask("\n[bold cyan]You[/bold cyan]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Goodbye![/yellow]")
            break
        
        if not user_input.strip():
            continue
        
        if user_input.lower() in ("/exit", "/quit", "/sair"):
            break
        
        if user_input.lower() == "/budget":
            console.print(json.dumps(darwin.budget.summary(), indent=2))
            continue
        
        if user_input.lower() == "/agents":
            console.print(darwin.registry.summary())
            continue
        
        if user_input.lower() == "/reload":
            darwin.registry.reload()
            console.print("[green]Agents reloaded![/green]")
            continue
        
        # Process with chat mode
        with console.status("[cyan]Thinking...[/cyan]"):
            response = _chat_response(darwin, user_input)
        
        console.print(Markdown(response))


def _chat_response(darwin: DarwinOrchestrator, task: str) -> str:
    """Single-turn chat response with tool execution."""
    from darwin.tools.tool_executor import (
        try_execute_python, try_execute_web_search, detect_web_search_intent,
    )
    
    messages = [{"role": "user", "content": task}]
    
    # Web search if needed
    if detect_web_search_intent(task):
        web_op = try_execute_web_search(task, "", darwin.web_searcher)
        if web_op and web_op.get("success") and web_op.get("search_context"):
            ctx = web_op["search_context"]
            messages = [{"role": "user", "content": ctx + "\n\nBased on the above: " + task}]
    
    try:
        result = darwin.caller.call(
            capability="qa",
            messages=messages,
            max_tokens=2048,
            task_label="chat",
        )
        content = result["content"]
        
        # Execute Python if present
        py_op = try_execute_python(task, content, darwin.python_executor)
        if py_op and py_op.get("success"):
            return py_op["enriched_content"]
        
        return content
    except Exception as e:
        return f"[red]Error: {e}[/red]"


# ─── Command: Project ───

def cmd_project(args: argparse.Namespace):
    """Full Project Manager workflow."""
    darwin = build_darwin(args.config)
    task = args.task or Prompt.ask("[bold cyan]Describe your project[/bold cyan]")
    
    if not task.strip():
        console.print("[red]Task cannot be empty[/red]")
        return
    
    console.print(Panel.fit(
        f"[bold]Project Task:[/bold] {task}\n"
        f"[dim]Config: {args.config}[/dim]",
        title="[bold green]Darwin Project Manager[/bold green]",
        border_style="green"
    ))
    
    if not args.no_confirm:
        if not Confirm.ask("Start project execution?"):
            console.print("[yellow]Cancelled[/yellow]")
            return
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task_id = progress.add_task("[cyan]Running Darwin Project Manager...[/cyan]", total=None)
        result = darwin.run(task)
        progress.update(task_id, completed=True)
    
    _display_project_result(result)


def _display_project_result(result: dict):
    """Display project execution result beautifully."""
    final_answer = result.get("final_answer", "")
    budget = result.get("budget_summary", {})
    exec_log = result.get("execution_log", [])
    plan = result.get("plan", {})
    
    console.print(Panel(
        Markdown(final_answer),
        title="[bold]Final Result[/bold]",
        border_style="green"
    ))
    
    # Budget table
    if budget:
        table = Table(title="Budget Summary", show_header=True)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Daily Limit", f"${budget.get('daily_limit_usd', 0):.4f}")
        table.add_row("Spent", f"${budget.get('spent_usd', 0):.4f}")
        table.add_row("Remaining", f"${budget.get('remaining_usd', 0):.4f}")
        table.add_row("Status", "OK" if budget.get('remaining_usd', 0) > 0 else "[red]EXCEEDED[/red]")
        console.print(table)
    
    # Execution log
    if exec_log:
        table = Table(title="Execution Log", show_header=True)
        table.add_column("#", style="dim")
        table.add_column("Description", style="cyan")
        table.add_column("Agent", style="green")
        table.add_column("Type", style="yellow")
        table.add_column("Validated", style="magenta")
        table.add_column("Cost", style="red")
        
        for entry in exec_log:
            table.add_row(
                str(entry.get("index", "") + 1),
                entry.get("description", "")[:50],
                entry.get("agent_used", ""),
                entry.get("artifact_type", ""),
                "✓" if entry.get("validation_passed") else "✗",
                f"${entry.get('cost_usd', 0):.6f}"
            )
        console.print(table)


# ─── Command: Debate ───

def cmd_debate(args: argparse.Namespace):
    """Structured debate pattern."""
    from darwin.orchestrator.graph import build_darwin
    
    darwin = build_darwin(args.config)
    proposition = args.proposition or Prompt.ask("[bold cyan]Enter the proposition to debate[/bold cyan]")
    
    if not proposition.strip():
        console.print("[red]Proposition cannot be empty[/red]")
        return
    
    console.print(Panel.fit(
        f"[bold]Proposition:[/bold] {proposition}\n"
        f"[dim]Rounds: {args.rounds} | Proponent: {args.proponent or 'auto'} | "
        f"Opponent: {args.opponent or 'auto'} | Judge: {args.judge or 'auto'}[/dim]",
        title="[bold magenta]Darwin Debate[/bold magenta]",
        border_style="magenta"
    ))
    
    config = DebateConfig(
        proponent_agent=args.proponent or None,
        opponent_agent=args.opponent or None,
        judge_agent=args.judge or None,
        max_rounds=args.rounds,
    )
    
    engine = create_debate_engine(
        proposition=proposition,
        proponent_agent=args.proponent,
        opponent_agent=args.opponent,
        judge_agent=args.judge,
        max_rounds=args.rounds,
        orchestrator=darwin,
    )
    
    with console.status("[magenta]Running debate...[/magenta]"):
        result = engine.debate(proposition, args.context or "")
    
    _display_debate_result(result)


def _display_debate_result(result: DebateResult):
    """Display debate result beautifully."""
    # Decision banner
    decision_colors = {
        "PROPONENT": "green",
        "OPPONENT": "red", 
        "SYNTHESIS": "blue",
    }
    color = decision_colors.get(result.decision, "white")
    
    console.print(Panel.fit(
        f"[bold {color}]{result.decision}[/bold {color}] "
        f"([bold]Confidence:[/bold] {result.confidence:.0%})",
        title="[bold]Debate Decision[/bold]",
        border_style=color
    ))
    
    # Reasoning
    console.print(Markdown(f"**Reasoning:**\n{result.reasoning}"))
    
    # Key factors
    if result.key_factors:
        table = Table(title="Key Factors", show_header=True)
        table.add_column("#", style="dim")
        table.add_column("Factor", style="cyan")
        for i, f in enumerate(result.key_factors, 1):
            table.add_row(str(i), f)
        console.print(table)
    
    # Strengths
    col1 = Table(title="Proponent Strengths", show_header=False)
    col1.add_column("Point", style="green")
    for s in result.proponent_strengths:
        col1.add_row(f"• {s}")
    
    col2 = Table(title="Opponent Strengths", show_header=False)
    col2.add_column("Point", style="red")
    for s in result.opponent_strengths:
        col2.add_row(f"• {s}")
    
    from rich.columns import Columns
    console.print(Columns([col1, col2], equal=True, expand=True))
    
    # Unresolved issues
    if result.unresolved_issues:
        console.print("[yellow]Unresolved Issues:[/yellow]")
        for i in result.unresolved_issues:
            console.print(f"  • {i}")
    
    # Synthesis
    if result.synthesis_proposal:
        console.print(Panel(
            Markdown(f"**Synthesis Proposal:**\n{result.synthesis_proposal}"),
            title="[bold blue]Synthesis[/bold blue]",
            border_style="blue"
        ))
    
    # Conditions
    if result.conditions:
        console.print("[blue]Conditions:[/blue]")
        for c in result.conditions:
            console.print(f"  • {c}")
    
    # Cost & time
    console.print(f"\n[dim]Cost: ${result.total_cost_usd:.6f} | Time: {result.duration_seconds:.1f}s | Turns: {result.total_turns}[/dim]")


# ─── Command: Budget ───

def cmd_budget(args: argparse.Namespace):
    """Show budget status."""
    darwin = build_darwin(args.config)
    summary = darwin.budget.summary()
    
    table = Table(title="Token Budget", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    
    for key, value in summary.items():
        if isinstance(value, float):
            table.add_row(key.replace("_", " ").title(), f"${value:.6f}")
        else:
            table.add_row(key.replace("_", " ").title(), str(value))
    
    console.print(table)
    
    if args.details:
        # Show daily usage log
        log_path = Path("logs/token_usage.jsonl")
        if log_path.exists():
            console.print("\n[bold]Recent Usage:[/bold]")
            lines = log_path.read_text().strip().split("\n")
            for line in lines[-10:]:
                try:
                    entry = json.loads(line)
                    console.print(f"  {entry.get('timestamp', '')[:19]} | "
                                f"{entry.get('agent_id', '')} | "
                                f"${entry.get('cost_usd', 0):.6f} | "
                                f"{entry.get('input_tokens', 0)}+{entry.get('output_tokens', 0)} tokens")
                except:
                    pass


# ─── Command: Agents ───

def cmd_agents(args: argparse.Namespace):
    """List and manage agents."""
    darwin = build_darwin(args.config)
    
    if args.list:
        console.print(darwin.registry.summary())
    
    if args.add:
        # Interactive agent addition
        console.print("[yellow]Agent addition not yet implemented via CLI. Edit config/agents.yaml directly.[/yellow]")
    
    if args.reload:
        darwin.registry.reload()
        console.print("[green]Agents reloaded from config![/green]")
    
    if args.validate:
        # Validate all agents
        registry = AgentRegistry(args.config)
        for agent in registry.all():
            console.print(f"  ✓ {agent.agent_id} ({agent.provider}/{agent.tier})")


# ─── Command: Config ───

def cmd_config(args: argparse.Namespace):
    """Manage configuration."""
    if args.show:
        config_path = Path(args.config)
        if config_path.exists():
            console.print(Syntax(config_path.read_text(), "yaml", theme="monokai"))
        else:
            console.print(f"[red]Config not found: {config_path}[/red]")
    
    if args.edit:
        import subprocess
        editor = os.environ.get("EDITOR", "notepad" if os.name == "nt" else "vim")
        subprocess.run([editor, args.config])


# ─── Main ───

def main():
    load_env()
    
    parser = argparse.ArgumentParser(
        prog="darwin",
        description="Darwin v2 - Multi-agent AI Orchestrator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  darwin chat                           # Interactive chat
  darwin chat "What is Python?"         # Single question
  darwin project "Build a REST API"     # Full project manager
  darwin debate "Should we use Rust?"   # Structured debate
  darwin budget                         # Show budget
  darwin agents --list                  # List agents
  darwin config --show                  # View config
        """
    )
    
    parser.add_argument(
        "-c", "--config",
        default="config/agents.yaml",
        help="Path to agents.yaml config"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose logging"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Chat command
    chat_parser = subparsers.add_parser("chat", help="Interactive chat mode")
    chat_parser.add_argument("task", nargs="?", help="Single question (non-interactive)")
    
    # Project command
    project_parser = subparsers.add_parser("project", help="Full Project Manager")
    project_parser.add_argument("task", nargs="?", help="Project description")
    project_parser.add_argument("--no-confirm", action="store_true", help="Skip confirmation")
    
    # Debate command
    debate_parser = subparsers.add_parser("debate", help="Structured debate pattern")
    debate_parser.add_argument("proposition", nargs="?", help="Proposition to debate")
    debate_parser.add_argument("--rounds", type=int, default=2, help="Number of rounds")
    debate_parser.add_argument("--proponent", help="Proponent agent ID")
    debate_parser.add_argument("--opponent", help="Opponent agent ID")
    debate_parser.add_argument("--judge", help="Judge agent ID")
    debate_parser.add_argument("--context", help="Additional context")
    
    # Budget command
    budget_parser = subparsers.add_parser("budget", help="Budget tracking")
    budget_parser.add_argument("--details", action="store_true", help="Show recent usage")
    
    # Agents command
    agents_parser = subparsers.add_parser("agents", help="Agent management")
    agents_parser.add_argument("--list", action="store_true", help="List all agents")
    agents_parser.add_argument("--reload", action="store_true", help="Reload agents")
    agents_parser.add_argument("--validate", action="store_true", help="Validate agents")
    agents_parser.add_argument("--add", action="store_true", help="Add agent")
    
    # Config command
    config_parser = subparsers.add_parser("config", help="Configuration")
    config_parser.add_argument("--show", action="store_true", help="Show config")
    config_parser.add_argument("--edit", action="store_true", help="Edit config")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Setup logging
    logger = setup_logging(args.config, args.verbose)
    
    # Validate config exists
    if not Path(args.config).exists():
        console.print(f"[red]Config not found: {args.config}[/red]")
        console.print("[yellow]Run 'darwin config --edit' to create one[/yellow]")
        return
    
    # Dispatch
    try:
        if args.command == "chat":
            if args.task:
                # Single question
                darwin = build_darwin(args.config)
                with console.status("[cyan]Thinking...[/cyan]"):
                    response = _chat_response(darwin, args.task)
                console.print(Markdown(response))
            else:
                cmd_chat(args)
        elif args.command == "project":
            cmd_project(args)
        elif args.command == "debate":
            cmd_debate(args)
        elif args.command == "budget":
            cmd_budget(args)
        elif args.command == "agents":
            cmd_agents(args)
        elif args.command == "config":
            cmd_config(args)
        else:
            parser.print_help()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted[/yellow]")
    except Exception as e:
        logger.exception("CLI error")
        console.print(f"[red]Error: {e}[/red]")
        if args.verbose:
            raise


if __name__ == "__main__":
    main()