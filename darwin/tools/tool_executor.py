"""
Darwin Project v2 — Tool Executor (Python + Web Search)

Detecta intenção de execução de código Python ou busca na web
na resposta de um agente e executa automaticamente.

Complementa o file_executor.py para fechar o ciclo:
  file_executor  → salvar/ler arquivos
  tool_executor  → rodar Python, buscar na web
"""

from __future__ import annotations

import logging
import re

from darwin.tools.python_executor import PythonExecutor
from darwin.tools.web_search import WebSearcher

logger = logging.getLogger("darwin.tools.tool_executor")

# Sinais de intenção de execução de Python
PYTHON_RUN_SIGNALS = [
    r"execut[ae]", r"rod[ae]", r"rodar", r"executar", r"run",
    r"calcul[ae]", r"process[ae]", r"analisa[re]",
    r"gerar? (?:o |um )?gráfico", r"plotar?", r"visualizar?",
]

# Sinais de intenção de busca web (rede de segurança secundária — o sinal
# principal e mais confiável é o campo explícito `needs_web_search` que o
# planner agora define por subtarefa; ver darwin/planning/planner.py).
# Usamos radicais de palavra (\w*) em vez de classes de caractere único
# (ex: "busca[re]") porque o texto gerado pelo LLM varia a cada execução
# ("busca", "buscas", "buscar", "buscando" etc. precisam TODOS bater).
WEB_SEARCH_SIGNALS = [
    r"pesquis\w*", r"busc\w*", r"procur\w*", r"search",
    r"mecanismos? de busca", r"consultar? (?:a web|a internet|fontes online)",
    r"encontrar? (?:na web|online|na internet)",
    r"informaç[õo]es? (?:atuais|recentes|online)", r"notici\w*",
    r"dados (?:atuais|recentes)", r"verificar? online",
    r"acessar? (?:artigos|sites|páginas|links|urls?)",
]

# Extrai blocos de código Python da resposta
PYTHON_CODE_PATTERN = re.compile(
    r"```(?:python|py)\s*\n(.*?)```",
    re.DOTALL | re.IGNORECASE
)

# Extrai query de busca da descrição da subtarefa
SEARCH_QUERY_PATTERN = re.compile(
    r"(?:pesquisar?|buscar?|search|procurar?)\s+(?:sobre|por|:\s*)?[\"']?([^\"'\n]{5,100})[\"']?",
    re.IGNORECASE
)


def detect_python_intent(subtask_description: str) -> bool:
    desc_lower = subtask_description.lower()
    return any(re.search(p, desc_lower) for p in PYTHON_RUN_SIGNALS)


def detect_web_search_intent(subtask_description: str, explicit: bool | None = None) -> bool:
    """Detecta se a subtarefa precisa de busca web real.

    Prioriza o sinal explícito `needs_web_search` vindo do planner (mais
    confiável, pois o próprio LLM que escreveu a descrição já classificou a
    intenção). Só cai no regex sobre o texto livre quando não há sinal
    explícito disponível (ex: chamadas legadas, ou plano antigo sem o campo).
    """
    if explicit is not None:
        return explicit
    desc_lower = subtask_description.lower()
    return any(re.search(p, desc_lower) for p in WEB_SEARCH_SIGNALS)


def extract_python_code(agent_response: str) -> str | None:
    """Extrai o primeiro bloco de código Python da resposta do agente."""
    match = PYTHON_CODE_PATTERN.search(agent_response)
    return match.group(1).strip() if match else None


def extract_search_query(subtask_description: str, agent_response: str, explicit_query: str = "") -> str:
    """Extrai a query de busca.

    Prioriza a `search_query` explícita definida pelo planner. Só recorre ao
    regex sobre a descrição livre (menos confiável) se não houver query
    explícita disponível.
    """
    if explicit_query:
        return explicit_query.strip()

    # Tenta extrair da descrição
    match = SEARCH_QUERY_PATTERN.search(subtask_description)
    if match:
        return match.group(1).strip()

    # Fallback: usa a descrição inteira (resumida)
    return subtask_description[:100].strip()


def format_sources_block(results: list[dict]) -> str:
    """Formata uma lista compacta 'título — URL' a partir dos resultados de busca.

    Esse bloco é anexado ao INÍCIO do conteúdo salvo da subtarefa (ver graph.py),
    justamente para sobreviver a truncamentos de contexto entre subtarefas — o
    texto livre escrito pelo agente pode ou não preservar as URLs, mas esse
    bloco garante que elas sempre cheguem às subtarefas seguintes.
    """
    if not results:
        return ""
    lines = ["**Fontes consultadas nesta busca (use estes títulos/URLs exatamente, não altere nem invente outras):**"]
    for r in results:
        title = (r.get("title") or "").strip()
        url = (r.get("url") or "").strip()
        if url:
            lines.append(f"- {title} — {url}")
    return "\n".join(lines)


def try_execute_python(
    subtask_description: str,
    agent_response: str,
    python_executor: PythonExecutor,
) -> dict | None:
    """
    Detecta e executa código Python da resposta do agente.
    Retorna resultado da execução ou None se não havia código.
    """
    if not detect_python_intent(subtask_description):
        return None

    code = extract_python_code(agent_response)
    if not code:
        logger.debug("[tool_executor] Intenção de Python detectada mas nenhum bloco de código encontrado.")
        return None

    logger.info(f"[tool_executor] Executando Python ({len(code)} chars)...")
    result = python_executor.run(code)

    print(result.display())

    return {
        "tool": "python",
        "success": result.success,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit_code": result.exit_code,
        "duration": result.duration_seconds,
        "script_path": result.script_path,
        # Enriquece a resposta do agente com o output real
        "enriched_content": (
            f"{agent_response}\n\n"
            f"**Output da execução:**\n```\n{result.stdout or '(sem output)'}\n```"
            + (f"\n**Erros:**\n```\n{result.stderr}\n```" if result.stderr else "")
        ) if result.success else agent_response,
    }


def try_execute_web_search(
    subtask_description: str,
    agent_response: str,
    web_searcher: WebSearcher,
    needs_web_search: bool | None = None,
    search_query: str = "",
) -> dict | None:
    """
    Detecta e executa busca na web, enriquecendo o contexto da subtarefa.
    Retorna resultado da busca ou None se não havia intenção de busca.

    `needs_web_search` e `search_query` vêm do planner (Subtask.needs_web_search
    / Subtask.search_query) quando disponíveis, e têm prioridade sobre a
    detecção por regex.
    """
    if not detect_web_search_intent(subtask_description, explicit=needs_web_search):
        return None

    query = extract_search_query(subtask_description, agent_response, explicit_query=search_query)
    logger.info(f"[tool_executor] Buscando na web: '{query}'")

    search_result = web_searcher.search(query)
    context = search_result.to_context()

    if search_result.success and search_result.results:
        print(f"      [🔍] Web search: {len(search_result.results)} resultados para '{query}'")
        for r in search_result.results[:3]:
            print(f"         · {r.title[:60]}")

        # Título + snippet curto não dão material suficiente para um relatório
        # substancial — o agente acaba "completando" os detalhes que faltam
        # (datas, nomes de produtos, empresas) por conta própria, ou seja,
        # inventando. Para mitigar isso, buscamos o conteúdo real das 2
        # primeiras páginas e anexamos ao contexto como material de apoio.
        pages_context = []
        for r in search_result.results[:2]:
            try:
                page = web_searcher.fetch_page(r.url, max_chars=1500)
                if page.success and page.text:
                    pages_context.append(
                        f"--- Conteúdo de '{r.title}' ({r.url}) ---\n{page.text[:1500]}"
                    )
            except Exception as e:
                logger.warning(f"[tool_executor] Falha ao buscar página '{r.url}': {e}")

        if pages_context:
            context = context + "\n\nConteúdo detalhado das principais fontes:\n\n" + "\n\n".join(pages_context)
    else:
        print(f"      [!] Web search falhou: {search_result.error}")

    return {
        "tool": "web_search",
        "success": search_result.success,
        "query": query,
        "results_count": len(search_result.results),
        # O contexto de busca vai enriquecer a próxima chamada ao agente
        "search_context": context,
        "results": search_result.to_dict()["results"],
    }
