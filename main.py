"""
Darwin Project v2 — CLI (Gerente de Projetos)

Dois modos de operação:
  - Modo CHAT (padrão): resposta direta com um único agente, sem planejamento
  - Modo PROJETO: GP completo com planejamento, aprovação, execução paralela e validação

Para ativar o modo projeto:
  - Prefixo explícito:     /projeto <tarefa>
  - Detecção automática:   tarefas complexas com múltiplos requisitos

Comandos internos: budget · agentes · reload · sair
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Carrega variáveis do .env automaticamente
_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

# Garante que a pasta de logs exista antes do FileHandler tentar abrir o
# arquivo — num checkout/extração nova (sem a pasta logs/ ainda criada),
# logging.FileHandler("logs/darwin.log") falhava com FileNotFoundError.
_log_dir = Path(__file__).parent / "logs"
_log_dir.mkdir(parents=True, exist_ok=True)
_log_path = _log_dir / "darwin.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(_log_path),
    ],
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

from darwin.orchestrator.graph import build_darwin
from darwin.agents.caller import AgentCaller

# ── Detecção automática de modo projeto ──────────────────────────────────────
# Palavras que indicam tarefa complexa com múltiplas etapas
PROJECT_SIGNALS = [
    "crie", "desenvolva", "construa", "implemente", "faça um", "faça uma",
    "gere um", "gere uma", "produza", "elabore", "redija", "escreva um relatório",
    "escreva uma análise", "monte", "estruture", "organize um", "planeje",
    "pesquise e", "levantamento", "análise completa", "documento", "relatório",
    "apresentação", "sistema", "pipeline", "script completo",
]

# Sinais que indicam execução de código — ativam modo projeto diretamente
CODE_EXECUTION_SIGNALS = [
    "execute", "executa", "executar", "rode", "rodar", "roda",
    "calcule", "calcular", "calcula", "processe", "processar",
    "gere um gráfico", "plote", "plotar", "visualize", "visualizar",
    "analise os dados", "analise o arquivo", "leia o arquivo",
]

def is_project_task(task: str) -> bool:
    """Detecta se a tarefa é complexa o suficiente para acionar o modo projeto."""
    task_lower = task.lower()
    # Sinais de execução de código ativam modo projeto diretamente (1 sinal basta)
    if any(signal in task_lower for signal in CODE_EXECUTION_SIGNALS):
        return True
    # Outros sinais de projeto: 2+ sinais ou tarefa longa com 1 sinal
    matches = sum(1 for signal in PROJECT_SIGNALS if signal in task_lower)
    return matches >= 2 or (matches >= 1 and len(task) > 120)


# ── Modo chat: resposta direta sem planejamento ───────────────────────────────

def chat_response(darwin, task: str) -> str:
    """Responde diretamente com um único agente, sem GP.
    Se a resposta contiver código Python, executa e anexa o output.
    Se a tarefa pedir busca web, busca antes de chamar o agente.
    """
    from darwin.tools.tool_executor import (
        try_execute_python, try_execute_web_search,
        detect_web_search_intent,
    )

    messages = [{"role": "user", "content": task}]

    # Web search: enriquece o contexto antes de chamar o agente
    if detect_web_search_intent(task):
        web_op = try_execute_web_search(task, "", darwin.web_searcher)
        if web_op and web_op.get("success") and web_op.get("search_context"):
            ctx = web_op["search_context"]
            messages = [{"role": "user", "content": ctx + "\n\nCom base nos resultados acima: " + task}]

    try:
        result = darwin.caller.call(
            capability="qa",
            messages=messages,
            max_tokens=2048,
            task_label="chat",
        )
        content = result["content"]

        # Python executor: detecta e roda código na resposta
        py_op = try_execute_python(task, content, darwin.python_executor)
        if py_op and py_op.get("success"):
            return py_op["enriched_content"]

        return content
    except Exception as e:
        return f"[Erro no modo chat: {e}]"


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Darwin Project v2")
    parser.add_argument("task", nargs="?")
    parser.add_argument("--budget", action="store_true")
    parser.add_argument("--agents", action="store_true")
    parser.add_argument("--config", default="config/agents.yaml")
    args = parser.parse_args()

    darwin = build_darwin(args.config)

    if args.agents:
        print(darwin.registry.summary())
        return
    if args.budget:
        print(json.dumps(darwin.budget.summary(), indent=2))
        return
    if args.task:
        _dispatch(darwin, args.task)
        return

    print("\nDarwin Project v2")
    print("Modo CHAT por padrão. Use /projeto <tarefa> para acionar o GP completo.")
    print("Comandos: budget · agentes · reload · sair\n")

    while True:
        try:
            raw = input("→ ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando.")
            break

        if not raw:
            continue
        if raw.lower() in ("sair", "exit", "quit"):
            break
        if raw.lower() == "budget":
            print(json.dumps(darwin.budget.summary(), indent=2))
            continue
        if raw.lower() == "agentes":
            print(darwin.registry.summary())
            continue
        if raw.lower() == "reload":
            darwin.registry.reload()
            print("Agentes recarregados.")
            continue

        _dispatch(darwin, raw)


def _dispatch(darwin, raw: str):
    """Decide entre modo chat e modo projeto e executa."""
    # Modo projeto forçado por prefixo
    if raw.startswith("/projeto ") or raw.startswith("#projeto "):
        task = raw.split(" ", 1)[1].strip()
        print(f"\n[Darwin] Modo projeto ativado.\n")
        _run_project(darwin, task)

    # Detecção automática
    elif is_project_task(raw):
        print(f"\n[Darwin] Tarefa complexa detectada → ativando modo projeto.")
        print(f"         (Use /chat <tarefa> para forçar modo chat)\n")
        _run_project(darwin, raw)

    else:
        # Modo chat direto
        response = chat_response(darwin, raw)
        print(f"\n{response}\n")


def _run_project(darwin, task: str):
    try:
        result = darwin.run(task)
        if result.get("final_answer"):
            print("─" * 60)
            print(result["final_answer"])
            print("─" * 60)
    except KeyboardInterrupt:
        print("\n[Darwin] Interrompido.")
    except Exception as e:
        print(f"\n[Erro] {e}")
        logging.getLogger("darwin.main").exception("Erro inesperado")


if __name__ == "__main__":
    main()
