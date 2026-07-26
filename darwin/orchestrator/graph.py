"""
Darwin Project v2 — Orquestrador GP (Gerente de Projetos)

Fluxo de 5 fases:
  1. Briefing      — recebe a tarefa
  2. Planejamento  — GP cria plano, usuário aprova
  3. Execução      — workers rodam em ordem (sequencial com feedback em tempo real)
  4. Validação     — validadores especializados por tipo de artefato
  5. Entrega       — síntese final + relatório de execução

Tarefas paralelas são agrupadas em batches e executadas juntas.
O usuário vê o feedback de cada worker em tempo real no terminal.
"""

from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from darwin.agents.caller import AgentCaller
from darwin.agents.registry import AgentRegistry
from darwin.budget.manager import BudgetExceededError, TokenBudgetManager
from darwin.handoff.manager import (
    HandoffConfig, HandoffEvent, HandoffManager,
    SubtaskSession, build_continuation_messages,
)
from darwin.planning.planner import ProjectPlan, ProjectPlanner, Subtask
from darwin.routing.complexity import STANDARD, PREMIUM, classify_subtask, escalate_tier
from darwin.tools.files import get_file_tools, FileTools
from darwin.tools.file_executor import try_execute_file_op, detect_file_intent, try_execute_archive_op
from darwin.tools.python_executor import get_python_executor, PythonExecutor
from darwin.tools.web_search import get_web_searcher, WebSearcher
from darwin.tools.tool_executor import try_execute_python, try_execute_web_search, format_sources_block
from darwin.validation.validators import ValidatorRegistry, ValidationResult

logger = logging.getLogger("darwin.orchestrator")

MAX_RETRIES = 2

# Quantos caracteres de cada subtarefa-dependência entram no contexto da
# próxima. 2500 ainda cortava no meio de itens/URLs quando 2-3 subtarefas de
# busca alimentavam uma única subtarefa de compilação (ex.: o 4º/5º item de
# uma lista de 5 ficava de fora, ou uma URL era cortada na metade) — isso
# forçava a subtarefa seguinte a "inventar" o que faltava para atender ao
# pedido original (ex.: completar até 5 itens). Aumentado para 6000 e o
# corte agora respeita fronteiras seguras (ver _smart_truncate) em vez de
# fatiar a string sem critério.
DEPENDENCY_CONTEXT_CHAR_LIMIT = 6000

# Casa qualquer URL http(s) dentro de texto livre ou de link markdown
# [texto](url) — usado pelo filtro anti-alucinação de fontes (ver
# DarwinOrchestrator._sanitize_unverified_urls).
URL_PATTERN = re.compile(r'https?://[^\s\)\]"\'<>]+')

# Padrões de nomes/rótulos GENÉRICOS que indicam que o LLM está preenchendo
# lacunas com placeholders em vez de usar (ou omitir) dados reais — ex.:
# "Modelo A", "Modelo B", "Modelo C" quando os nomes reais dos produtos já
# estavam disponíveis nas subtarefas anteriores, ou "Loja A/B/C",
# "Produto X1/Y2/Z3". Isto é uma segunda camada determinística (não
# depende de um LLM validador perceber isso) — ver _detect_placeholder_enumeration.
_PLACEHOLDER_NOUNS = (
    r"Modelo|Produto|Item|Op[cç][aã]o|Loja|Empresa|Marca|Dispositivo|"
    r"Celular|Smartphone|Fornecedor|Candidato|Participante|Alternativa"
)
PLACEHOLDER_LETTER_PATTERN = re.compile(
    rf"\b(?:{_PLACEHOLDER_NOUNS})\s+[A-E](?![a-zA-Z0-9])", re.IGNORECASE
)
PLACEHOLDER_CODE_PATTERN = re.compile(
    r"\b[A-Z]\d(?:\s*/\s*[A-Z]\d){1,}\b"
)
PLACEHOLDER_SLASH_LETTERS_PATTERN = re.compile(
    r"\b[A-Z](?:\s*/\s*[A-Z]){1,}\b"
)


def _smart_truncate(text: str, limit: int) -> str:
    """Corta `text` em até `limit` caracteres sem quebrar no meio de uma URL
    ou palavra. Evita o caso observado em produção onde uma URL/nome de
    produto era cortado ao meio, deixando a próxima subtarefa da cadeia sem
    esse dado (e sem saber que faltava algo — o que empurrava o LLM a
    inventar um substituto genérico).
    """
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # Se o corte caiu dentro de uma URL em andamento (não tem espaço/fim de
    # linha depois do último "http" antes do limite), recua até antes dela.
    last_http = max(cut.rfind("http://"), cut.rfind("https://"))
    if last_http != -1 and " " not in cut[last_http:] and "\n" not in cut[last_http:]:
        cut = cut[:last_http]
    else:
        # Caso contrário, recua até a última quebra de linha ou espaço para
        # não cortar uma palavra/nome de produto ao meio.
        last_break = max(cut.rfind("\n"), cut.rfind(". "), cut.rfind(", "))
        if last_break > limit * 0.6:  # só recua se não perder conteúdo demais
            cut = cut[:last_break + 1]
    return cut.rstrip() + "\n[...conteúdo truncado...]"


def _detect_placeholder_enumeration(text: str) -> list[str]:
    """Detecta rótulos genéricos (Modelo A/B/C, Produto X1/Y2/Z3, Loja A/B/C)
    que indicam fabricação por enumeração — o LLM "completando" uma lista com
    placeholders em vez de usar nomes reais das fontes ou omitir o item.

    É uma checagem determinística (regex), não um julgamento de outro LLM,
    porque validadores baseados em LLM (principalmente modelos pequenos/
    gratuitos) já demonstraram não pegar esse padrão de forma confiável,
    especialmente sob pressão de "complete a lista".
    """
    issues = []
    letter_hits = set(m.group(0) for m in PLACEHOLDER_LETTER_PATTERN.finditer(text))
    if len(letter_hits) >= 2:
        issues.append(
            "Nomes genéricos por enumeração detectados (ex.: "
            f"{', '.join(sorted(letter_hits)[:5])}) — parecem placeholders "
            "no lugar de nomes reais de produtos/entidades."
        )
    if PLACEHOLDER_CODE_PATTERN.search(text):
        issues.append(
            "Códigos genéricos por enumeração detectados (ex.: X1/Y2/Z3) — "
            "parecem placeholders fabricados."
        )
    if PLACEHOLDER_SLASH_LETTERS_PATTERN.search(text):
        issues.append(
            "Lista de letras genéricas detectada (ex.: A/B/C) no lugar de "
            "nomes reais de entidades."
        )
    return issues


def build_no_invention_rules(original_task: str) -> str:
    """Regras anti-invenção/anti-generalização, injetadas em toda subtarefa que
    consome resultado de outra (compilação, análise, revisão, síntese final).

    Objetivo: o agente não pode inventar/completar dados que faltam, mas
    também não pode "fugir" para generalizações vagas como desculpa para não
    detalhar o que de fato existe nas fontes. Onde há dado real, ele deve ser
    específico; onde não há dado suficiente, o tópico deve ser omitido (ou
    apontado como lacuna), a menos que a tarefa original do usuário peça
    explicitamente estimativas/opinião/complemento de conhecimento geral.
    """
    return (
        "\n\nREGRAS OBRIGATÓRIAS SOBRE DADOS E FONTES (não ignore isso):\n"
        "1. Use apenas fatos, números, nomes, datas, URLs e citações que "
        "estejam EXPLICITAMENTE presentes no conteúdo das subtarefas acima "
        "(incluindo qualquer seção 'Fontes consultadas'). Não invente, "
        "estime ou 'complete' nada que não esteja lá, mesmo que pareça "
        "plausível.\n"
        "2. Se um tópico específico não tiver dados suficientes nas "
        "subtarefas anteriores, NÃO tente compensar com conhecimento "
        "genérico ou generalizações vagas para preencher espaço. Prefira: "
        "(a) omitir esse tópico do resultado, ou (b) citar brevemente, em "
        "uma seção separada de lacunas, que não foram encontrados dados "
        "suficientes sobre ele especificamente.\n"
        "3. EXCEÇÃO: você só pode complementar com conhecimento geral ou "
        "fazer estimativas/opiniões além dos dados coletados SE a tarefa "
        "original do usuário pedir isso explicitamente (ex.: 'dê sua "
        "opinião', 'faça projeções', 'complemente com o que você souber', "
        "'mesmo sem confirmação'). Tarefa original do usuário: "
        f"\"{original_task[:300]}\"\n"
        "4. Isso NÃO é uma licença para ser genérico ou raso: onde HOUVER "
        "dado concreto nas subtarefas anteriores, seja específico — cite "
        "números, nomes, datas e URLs exatamente como aparecem. A regra é "
        "'não inventar', não é 'evitar detalhes reais que existem'.\n"
        "5. Sempre que fizer uma afirmação baseada em uma fonte, preserve o "
        "nome do veículo/site e, se disponível, a URL — não a descarte na "
        "hora de resumir.\n"
        "6. PROIBIDO fabricar blocos de 'Fontes consultadas', citações ou "
        "URLs que pareçam plausíveis mas não estejam copiadas literalmente "
        "do texto fornecido acima. Uma URL só é válida se aparecer, "
        "caractere por caractere, em um bloco 'Fontes consultadas' ou "
        "trecho de conteúdo já presente no contexto — nunca a escreva de "
        "memória, mesmo que o domínio (ex.: 'TechCrunch', 'Forbes', "
        "'McKinsey') pareça um veículo real e provável de cobrir o tema. "
        "Se quiser citar uma fonte para uma afirmação e não houver nenhuma "
        "URL real correspondente no contexto, cite apenas o texto sem "
        "inventar link, ou não cite nenhuma fonte para aquele trecho."
    )


# ── Estado do grafo ──────────────────────────────────────────────────────────

class DarwinState(TypedDict):
    messages: Annotated[list[dict], add_messages]
    task: str
    plan: dict | None
    execution_log: list[dict]
    final_answer: str
    budget_summary: dict
    handoff_log: list[dict]
    error: str | None
    # Resultados validados de cada subtarefa (índice -> conteúdo final).
    # Preenchido por _execution_node e lido por _delivery_node. Antes NÃO
    # estava declarado aqui — como o LangGraph só propaga entre nós as
    # chaves presentes no schema do estado (este TypedDict), essa chave
    # era descartada silenciosamente na transição execution -> delivery,
    # e _delivery_node sempre via um dict vazio, mesmo quando toda
    # subtarefa tinha sido executada e validada com sucesso. Isso fazia a
    # síntese final "achar" que tudo veio "[sem resultado]" mesmo com
    # dados reais disponíveis.
    _results: dict[int, str]


# ── Orquestrador ─────────────────────────────────────────────────────────────

class DarwinOrchestrator:
    def __init__(
        self,
        registry: AgentRegistry,
        budget: TokenBudgetManager,
        caller: AgentCaller,
        handoff_manager: HandoffManager,
        planner: ProjectPlanner,
        validators: ValidatorRegistry,
        file_tools: FileTools | None = None,
    ):
        self.registry = registry
        self.budget = budget
        self.caller = caller
        self.handoff_manager = handoff_manager
        self.planner = planner
        self.validators = validators
        self.file_tools = file_tools or get_file_tools()
        self.python_executor = get_python_executor()
        self.web_searcher = get_web_searcher()
        # URLs reais, vindas de buscas web de fato executadas nesta tarefa.
        # Usado como lista de verificação para detectar/remover fontes
        # fabricadas pelo LLM (ver _sanitize_unverified_urls). Reiniciado a
        # cada chamada de run().
        self._known_urls: set[str] = set()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(DarwinState)
        builder.add_node("briefing", self._briefing_node)
        builder.add_node("planning", self._planning_node)
        builder.add_node("execution", self._execution_node)
        builder.add_node("delivery", self._delivery_node)
        builder.set_entry_point("briefing")
        builder.add_edge("briefing", "planning")
        builder.add_edge("planning", "execution")
        builder.add_edge("execution", "delivery")
        builder.add_edge("delivery", END)
        return builder.compile()

    def run(self, task: str) -> DarwinState:
        logger.info(f"[orchestrator] Nova tarefa: {task[:100]}...")
        self._known_urls = set()  # nova tarefa, novo conjunto de fontes verificadas
        return self.graph.invoke({
            "messages": [{"role": "user", "content": task}],
            "task": task,
            "plan": None,
            "execution_log": [],
            "final_answer": "",
            "budget_summary": {},
            "handoff_log": [],
            "error": None,
        })

    def _sanitize_unverified_urls(self, text: str) -> str:
        """Remove/marca URLs que não vieram de nenhuma busca web real desta tarefa.

        Isto é uma segunda camada de defesa, independente de o LLM seguir as
        instruções de prompt (que modelos pequenos/gratuitos podem ignorar
        sob pressão do feedback do validador). Qualquer URL que não bate,
        caractere por caractere (ignorando barra final), com uma URL
        realmente devolvida pela tool de busca é tratada como fabricada.
        """
        if not text or not self._known_urls:
            return text

        known_normalized = {u.rstrip("/") for u in self._known_urls}

        def _replace(match: re.Match) -> str:
            url = match.group(0)
            if url.rstrip("/") in known_normalized:
                return url
            logger.warning(f"[orchestrator] URL não verificada removida do relatório: {url}")
            return "[fonte não verificada — removida automaticamente]"

        return URL_PATTERN.sub(_replace, text)

    # ── Fase 1: Briefing ─────────────────────────────────────────────────────

    def _briefing_node(self, state: DarwinState) -> dict:
        print(f"\n[Darwin] Tarefa recebida: {state['task'][:100]}")
        return {}

    # ── Fase 2: Planejamento ─────────────────────────────────────────────────

    def _planning_node(self, state: DarwinState) -> dict:
        print("\n[Darwin] Criando plano de projeto...\n")

        while True:
            try:
                plan = self.planner.create_plan(state["task"])
            except Exception as e:
                print(f"[Darwin] Erro ao criar plano: {e}")
                return {"error": str(e)}

            print(plan.display())

            print("  Aprovar plano? [s] Sim  [n] Não / revisar  [q] Cancelar")
            choice = input("  → ").strip().lower()

            if choice in ("s", "sim", "y", "yes", ""):
                print(f"\n  Plano aprovado. Salvo em logs/plans/plan_{plan.plan_id}.json\n")
                return {"plan": plan.to_dict()}

            elif choice in ("q", "quit", "cancelar"):
                return {"error": "Tarefa cancelada pelo usuário.", "final_answer": "Tarefa cancelada."}

            else:
                feedback = input("  Descreva o que deve mudar no plano: ").strip()
                if feedback:
                    state = {**state, "task": f"{state['task']}\n\n[Revisão solicitada: {feedback}]"}
                print("\n[Darwin] Recriando plano...\n")

    # ── Fase 3: Execução ─────────────────────────────────────────────────────

    def _execution_node(self, state: DarwinState) -> dict:
        if state.get("error") or not state.get("plan"):
            return {}

        plan_data = state["plan"]
        subtasks = [
            Subtask(**{k: v for k, v in s.items()
                      if k in Subtask.__dataclass_fields__})
            for s in plan_data["subtasks"]
        ]

        execution_log: list[dict] = []
        handoff_log: list[dict] = []
        results: dict[int, str] = {}   # index → resultado

        # Agrupa subtarefas em batches respeitando dependências
        batches = self._build_batches(subtasks)
        total_batches = len(batches)

        for batch_idx, batch in enumerate(batches):
            is_parallel = len(batch) > 1 and all(s.parallel for s in batch)

            if is_parallel:
                print(f"\n  [Batch {batch_idx+1}/{total_batches}] Executando {len(batch)} tarefas em paralelo:")
                for s in batch:
                    print(f"    · #{s.index+1} {s.description[:60]}")
                batch_results = self._run_parallel_batch(batch, subtasks, results, state["task"])
            else:
                print(f"\n  [Batch {batch_idx+1}/{total_batches}] Executando sequencialmente:")
                batch_results = {}
                for s in batch:
                    print(f"\n  → #{s.index+1} {s.description[:70]}")
                    result, events = self._run_single_subtask(s, subtasks, results, state["task"])
                    batch_results[s.index] = result
                    handoff_log.extend(events)

            for s in batch:
                r = batch_results.get(s.index, {})
                content = r.get("content", "[sem resultado]")
                results[s.index] = content

                # Validação do artefato — subtarefas de busca real na web
                # (needs_web_search=True) usam o SearchValidator (critério de
                # relevância/utilidade) em vez do validador genérico por
                # artifact_type, independentemente de artifact_type já que o
                # planejador classifica por tipo de saída (text/code/data),
                # não por origem do conteúdo.
                val_result, content_final = self._validate_with_retry(
                    s, content, state["task"],
                    source_context=r.get("_source_context", ""),
                    tier=r.get("_tier", STANDARD),
                )

                results[s.index] = content_final
                execution_log.append({
                    "index": s.index,
                    "description": s.description,
                    "agent_used": r.get("agent_id", "none"),
                    "artifact_type": s.artifact_type,
                    "validation_passed": val_result.passed,
                    "validation_score": val_result.score,
                    "retries": s.retries,
                    "cost_usd": r.get("cost_usd", 0.0),
                })

        return {"execution_log": execution_log, "handoff_log": handoff_log, "_results": results}

    def _build_batches(self, subtasks: list[Subtask]) -> list[list[Subtask]]:
        """Agrupa subtarefas em batches respeitando dependências."""
        batches: list[list[Subtask]] = []
        scheduled = set()

        while len(scheduled) < len(subtasks):
            ready = [
                s for s in subtasks
                if s.index not in scheduled
                and all(d in scheduled for d in s.depends_on)
            ]
            if not ready:
                # Dependência circular ou inválida — força tudo restante
                ready = [s for s in subtasks if s.index not in scheduled]

            # Agrupa paralelas juntas, sequenciais ficam sozinhas
            parallel = [s for s in ready if s.parallel]
            sequential = [s for s in ready if not s.parallel]

            if parallel:
                batches.append(parallel)
                for s in parallel:
                    scheduled.add(s.index)

            for s in sequential:
                batches.append([s])
                scheduled.add(s.index)

        return batches

    def _run_parallel_batch(
        self,
        batch: list[Subtask],
        all_subtasks: list[Subtask],
        results: dict[int, str],
        task: str,
    ) -> dict[int, dict]:
        batch_results = {}
        with ThreadPoolExecutor(max_workers=min(len(batch), 4)) as executor:
            futures = {
                executor.submit(self._run_single_subtask, s, all_subtasks, results, task): s
                for s in batch
            }
            for future in as_completed(futures):
                s = futures[future]
                try:
                    result, _ = future.result()
                    batch_results[s.index] = result
                    print(f"    ✓ #{s.index+1} concluído por '{result.get('agent_id', '?')}'")
                except Exception as e:
                    logger.error(f"[executor] Erro na subtarefa #{s.index+1}: {e}")
                    batch_results[s.index] = {"content": f"[ERRO: {e}]", "agent_id": "none"}
        return batch_results

    def _run_single_subtask(
        self,
        subtask: Subtask,
        all_subtasks: list[Subtask],
        results: dict[int, str],
        task: str,
    ) -> tuple[dict, list[dict]]:
        # Monta contexto das dependências
        context_parts = []
        for dep_idx in subtask.depends_on:
            if dep_idx in results:
                dep_desc = all_subtasks[dep_idx].description if dep_idx < len(all_subtasks) else f"subtarefa {dep_idx+1}"
                context_parts.append(
                    f"Resultado de '{dep_desc}':\n"
                    f"{_smart_truncate(results[dep_idx], DEPENDENCY_CONTEXT_CHAR_LIMIT)}"
                )

        messages = [{"role": "user", "content": subtask.description}]
        if context_parts:
            context_str = "\n\n".join(context_parts)
            # Qualquer subtarefa que consome resultado de outra (compilar,
            # analisar, revisar, sintetizar) recebe as mesmas regras
            # anti-invenção/anti-generalização — antes só as subtarefas de
            # busca e a síntese final recebiam isso, deixando as etapas
            # intermediárias livres para "completar" ou generalizar dados
            # que faltavam.
            messages = [{"role": "user", "content": (
                f"Contexto de subtarefas anteriores:\n{context_str}\n\n"
                f"Sua tarefa: {subtask.description}"
                f"{build_no_invention_rules(task)}"
            )}]

        # Se a subtarefa tem intenção de salvar arquivo, injeta o conteúdo
        # completo de TODAS as subtarefas anteriores — não só as dependências.
        # Isso garante que o documento inteiro seja salvo, não só o último trecho.
        file_intent = detect_file_intent(subtask.description)
        if file_intent and file_intent["action"] == "write" and results:
            all_previous = "\n\n".join(
                f"=== Subtarefa {i+1} ===\n{results[i]}"
                for i in range(subtask.index)
                if i in results and results[i] and not results[i].startswith("[ERRO")
            )
            if all_previous:
                messages = [{
                    "role": "user",
                    "content": (
                        f"Aqui está o conteúdo completo produzido pelas subtarefas anteriores:\n\n{all_previous}\n\n"
                        f"Sua tarefa: {subtask.description}\n"
                        f"IMPORTANTE: Consolide todo o conteúdo acima em um único documento coerente "
                        f"e retorne-o dentro de um bloco de código markdown."
                        f"{build_no_invention_rules(task)}"
                    )
                }]

        # Tool: web search — enriquece o contexto ANTES de chamar o agente
        web_op = try_execute_web_search(
            subtask.description,
            "",
            self.web_searcher,
            needs_web_search=getattr(subtask, "needs_web_search", None),
            search_query=getattr(subtask, "search_query", ""),
        )
        if web_op and web_op.get("success") and web_op.get("search_context"):
            # Registra as URLs reais desta busca ANTES de qualquer chamada ao
            # LLM, para que o filtro anti-alucinação (_sanitize_unverified_urls)
            # já reconheça essas URLs como legítimas.
            for r in web_op.get("results", []):
                if r.get("url"):
                    self._known_urls.add(r["url"])

            search_ctx = web_op["search_context"]
            if messages:
                original = messages[-1]["content"]
                messages[-1]["content"] = (
                    f"{search_ctx}\n\n"
                    "IMPORTANTE: os resultados de busca acima são reais, foram obtidos "
                    "agora mesmo através de uma busca real na web, e podem incluir datas "
                    "ou eventos posteriores à sua data de treinamento — isso é esperado e "
                    "não indica erro. Não questione a validade dessas informações nem as "
                    "trate como impossíveis; use-as como fonte de verdade.\n"
                    "Ao escrever sua resposta, mantenha o nome do site/veículo e a URL de "
                    "cada fonte que usar — não descarte isso ao resumir; a próxima "
                    "subtarefa da cadeia depende do seu texto para saber de onde veio "
                    "cada informação."
                    f"{build_no_invention_rules(task)}\n\n"
                    f"Com base nos resultados acima: {original}"
                )

        # Classifica a exigência da subtarefa ANTES de escolher o agente —
        # só heurística de texto/estrutura, sem chamar nenhum LLM (ver
        # darwin.routing.complexity). É isso que evita usar o agente mais
        # forte (tier=premium) pra tarefas mecânicas simples, reservando-o
        # pro que realmente precisa (código complexo, muitas dependências
        # pra conciliar, retry após reprovação do validador).
        tier = classify_subtask(
            subtask.description,
            subtask.capability,
            subtask.artifact_type,
            n_dependencies=len(subtask.depends_on),
        )

        candidates = self.registry.get_ranked(subtask.capability, tier=tier)
        if not candidates:
            return {"content": f"[ERRO: nenhum agente para capability '{subtask.capability}']", "agent_id": "none"}, []

        # O planejador (ver ProjectPlanner._assign_agents) já escolheu um
        # agente para esta subtarefa balanceando a carga entre TODAS as
        # subtarefas do plano (para não empilhar tudo no mesmo agente de
        # priority=0). Antes, este método recalculava tudo do zero e
        # sempre tentava o candidato de priority=0 primeiro, ignorando por
        # completo essa distribuição — fazendo o "Agente" mostrado no
        # plano aprovado nem sempre bater com o que de fato rodava, e
        # anulando o balanceamento. Aqui só reordenamos `candidates` para
        # tentar primeiro o agente já planejado (se ele ainda for um
        # candidato válido); a lista de fallback em caso de erro continua
        # completa, na mesma ordem de sempre.
        planned_agent = getattr(subtask, "assigned_agent", "") or ""
        if planned_agent and any(c.agent_id == planned_agent for c in candidates):
            candidates = sorted(
                candidates, key=lambda c: 0 if c.agent_id == planned_agent else 1
            )

        # Guarda o contexto original (dados de dependências + busca web +
        # fontes reais) para poder ser reaproveitado se o validador rejeitar
        # e for preciso fazer retry — sem isso, o retry só veria a resposta
        # anterior truncada + o feedback do validador, sem NENHUM dado real
        # em mãos, o que forçava o agente a inventar para satisfazer o
        # feedback (ex: "adicione uma citação/fonte").
        original_context = messages[-1]["content"] if messages else ""


        tried: list[str] = []
        handoff_events: list[dict] = []

        for attempt in range(MAX_RETRIES + 1):
            spec = next((c for c in candidates if c.agent_id not in tried), None)
            if not spec:
                break

            tried.append(spec.agent_id)
            session = SubtaskSession(
                agent_id=spec.agent_id,
                task=subtask.description,
                capability=subtask.capability,
                context_window=spec.context_window,
                messages=list(messages),
            )

            print(f"      Agente: {spec.agent_id}...", end=" ", flush=True)
            t0 = time.time()

            try:
                result = self.caller.call(
                    capability=subtask.capability,
                    messages=messages,
                    max_tokens=1024,
                    task_label=f"worker_{subtask.index+1}",
                    force_agent=spec.agent_id,
                )
                elapsed = time.time() - t0
                print(f"✓ ({elapsed:.1f}s, ${result.get('cost_usd', 0):.4f})")
                session.add_turn("assistant", result["content"],
                                 cost=result.get("cost_usd", 0),
                                 tokens=result.get("input_tokens", 0) + result.get("output_tokens", 0))

                # Anexa as fontes reais (título + URL) da busca ao conteúdo
                # que fica salvo em `results[]`, independente do que o agente
                # escreveu no texto. Isso garante que as URLs sobrevivam até
                # as subtarefas seguintes (compilar/analisar/sintetizar),
                # mesmo que o próprio agente não as tenha repetido na
                # resposta, e mesmo que o texto seja truncado depois — o
                # bloco fica no topo, então é a última coisa a ser cortada.
                if web_op and web_op.get("success") and web_op.get("results"):
                    sources_block = format_sources_block(web_op["results"])
                    if sources_block:
                        result["content"] = f"{sources_block}\n\n{result['content']}"

                # Filtro anti-alucinação: remove qualquer URL que o LLM tenha
                # escrito e que não corresponda a nenhuma fonte real coletada
                # nesta tarefa (proteção mesmo se o modelo ignorar as regras
                # de prompt sobre não fabricar fontes).
                result["content"] = self._sanitize_unverified_urls(result["content"])

                # Guarda o contexto original junto do resultado, para o
                # retry de validação (ver _validate_with_retry) poder
                # reaproveitar os dados/fontes reais em vez de inventar.
                result["_source_context"] = original_context
                result["_tier"] = tier

                # Tool: executa código Python se presente na resposta
                py_op = try_execute_python(subtask.description, result["content"], self.python_executor)
                if py_op and py_op.get("success"):
                    result["content"] = py_op["enriched_content"]

                # Tool: salva/lê arquivo simples
                file_op = try_execute_file_op(subtask.description, result["content"], self.file_tools)
                if file_op and file_op.get("success"):
                    print(f"      {file_op['message']}")
                elif file_op and not file_op.get("success"):
                    print(f"      [!] Erro ao salvar arquivo: {file_op.get('error')}")

                # Tool: operações ZIP e pastas
                archive_op = try_execute_archive_op(subtask.description, result["content"], self.file_tools)
                if archive_op and archive_op.get("success"):
                    print(f"      {archive_op['message']}")

                reason = self.handoff_manager.should_handoff(session)
                if reason:
                    next_spec = next((c for c in candidates if c.agent_id not in tried), None)
                    if next_spec:
                        event = self.handoff_manager.execute_handoff(session, reason, next_spec.agent_id, self.caller)
                        handoff_events.append(event.to_dict())
                        messages = build_continuation_messages(subtask.description, event.compressed_context)
                        tried.append(spec.agent_id)
                        continue

                return result, handoff_events

            except BudgetExceededError as e:
                print(f"✗ budget")
                logger.error(f"[worker] Budget: {e}")
                return {"content": f"[ERRO DE BUDGET: {e}]", "agent_id": "none", "cost_usd": 0}, handoff_events

            except Exception as e:
                elapsed = time.time() - t0
                print(f"✗ ({elapsed:.1f}s)")
                logger.error(f"[worker] Erro em '{spec.agent_id}': {e}")
                continue

        return {"content": "[ERRO: todos os agentes falharam]", "agent_id": "none", "cost_usd": 0}, handoff_events

    def _validate_with_retry(
        self,
        subtask: Subtask,
        content: str,
        task: str,
        source_context: str = "",
        tier: str = STANDARD,
    ) -> tuple[ValidationResult, str]:
        """Valida o artefato e faz retry no worker se rejeitado (máx 2 vezes).

        `source_context` é o prompt original que gerou `content` (contendo
        dados de dependências, resultados de busca web e fontes reais). Sem
        isso, o retry só via a resposta anterior truncada + o feedback do
        validador — ou seja, nenhum dado real em mãos — o que empurrava o
        agente a inventar (ex: fabricar uma citação) só para "resolver" o
        apontamento do validador.
        """
        # Se o conteúdo original já tem um bloco real de fontes (anexado em
        # _run_single_subtask), guarda para poder recolocá-lo caso um retry
        # de validação reescreva o texto do zero e "esqueça" de repeti-lo.
        sources_prefix = ""
        if content.startswith("**Fontes consultadas"):
            marker = content.find("\n\n")
            if marker != -1:
                sources_prefix = content[:marker + 2]

        needs_web_search = bool(getattr(subtask, "needs_web_search", False))
        display_type = "search" if needs_web_search else subtask.artifact_type

        for attempt in range(MAX_RETRIES + 1):
            result = self.validators.validate(
                content,
                subtask.description,
                subtask.artifact_type,
                needs_web_search=needs_web_search,
                source_context=source_context,
            )

            # Segunda camada determinística, independente do julgamento do
            # LLM validador: nomes/rótulos genéricos por enumeração ("Modelo
            # A/B/C", "Produto X1/Y2/Z3") são um sinal de fabricação que
            # validadores LLM (especialmente modelos pequenos/gratuitos) não
            # pegam de forma confiável — sobretudo quando o próprio feedback
            # do validador está pressionando por "completude".
            placeholder_issues = _detect_placeholder_enumeration(content)
            if placeholder_issues and result.passed:
                result = ValidationResult(
                    passed=False,
                    score=min(result.score, 0.3),
                    issues=[*result.issues, *placeholder_issues],
                    feedback=(
                        (result.feedback + " ") if result.feedback else ""
                    ) + (
                        "Substitua os rótulos genéricos por nomes reais presentes "
                        "no contexto/dados originais, ou remova o item da lista se "
                        "o nome real não estiver disponível — nunca use um "
                        "placeholder para 'completar' a quantidade pedida."
                    ),
                )

            print(result.display(display_type))

            if result.passed:
                return result, content

            subtask.retries += 1
            if attempt >= MAX_RETRIES:
                print(f"  [!] Máximo de retries atingido. Entregando com aviso.")
                return result, content

            print(f"  [↻] Retry {attempt+1}/{MAX_RETRIES} com feedback do validador...")

            # Escala o tier antes de tentar de novo: uma reprovação do
            # validador é o sinal mais confiável de que o tier atual não deu
            # conta da tarefa — mais confiável que a classificação inicial,
            # que era só heurística de texto. Isso é o que garante que o
            # agente premium só entra quando de fato precisa, em vez de
            # repetir a mesma classe de modelo que já falhou.
            tier = escalate_tier(tier)
            print(f"      Escalando para tier '{tier}' na retentativa...")

            context_block = (
                f"Contexto/dados reais originais que você tinha disponíveis:\n{source_context[:3000]}\n\n"
                if source_context else ""
            )

            retry_messages = [{
                "role": "user",
                "content": (
                    f"Sua resposta anterior para a tarefa abaixo foi rejeitada pelo validador.\n\n"
                    f"Tarefa: {subtask.description}\n\n"
                    f"{context_block}"
                    f"Problemas identificados pelo validador:\n" +
                    "\n".join(f"- {i}" for i in result.issues) +
                    f"\n\nFeedback do validador:\n{result.feedback}\n\n"
                    f"Resposta anterior:\n{content[:1500]}\n\n"
                    "Por favor, corrija e reescreva levando o feedback em conta. "
                    "IMPORTANTE: o feedback do validador é um crítico automático que "
                    "não tem acesso aos dados reais e pode pedir coisas (ex.: 'adicione "
                    "uma citação', 'inclua um exemplo quantitativo') que simplesmente "
                    "não existem no contexto real acima. Se for esse o caso, NÃO invente "
                    "uma fonte, URL, número, nome ou exemplo para satisfazer o pedido — "
                    "em vez disso, atenda ao feedback de outras formas possíveis "
                    "(reestruturando, sendo mais claro, cortando afirmações vagas) ou "
                    "declare explicitamente que aquele dado específico não estava "
                    "disponível nas fontes coletadas. Um artefato mais modesto e 100% "
                    "fiel aos dados reais é sempre preferível a um mais 'completo' com "
                    "conteúdo fabricado."
                    f"{build_no_invention_rules(task)}"
                )
            }]

            try:
                retry_result = self.caller.call(
                    capability=subtask.capability,
                    messages=retry_messages,
                    max_tokens=1024,
                    task_label=f"worker_{subtask.index+1}_retry{attempt+1}",
                    tier=tier,
                )
                content = retry_result["content"]
                if sources_prefix and not content.startswith("**Fontes consultadas"):
                    content = f"{sources_prefix}\n\n{content}"
                content = self._sanitize_unverified_urls(content)
                print(f"      Retry por '{retry_result['agent_id']}': ✓")
            except Exception as e:
                logger.error(f"[validator] Retry falhou: {e}")
                break

        return result, content

    # ── Fase 4+5: Entrega ────────────────────────────────────────────────────

    def _delivery_node(self, state: DarwinState) -> dict:
        if state.get("error") or not state.get("plan"):
            return {"final_answer": state.get("error", "Sem resultado."), "budget_summary": self.budget.summary()}

        print("\n[Darwin] Sintetizando resultado final...\n")

        plan_data = state["plan"]
        exec_log = state.get("execution_log", [])
        results_raw = state.get("_results", {})

        subtask_results = "\n\n".join(
            f"Subtarefa {i+1}: {plan_data['subtasks'][i]['description']}\n{results_raw.get(i, '[sem resultado]')}"
            for i in range(len(plan_data["subtasks"]))
        )

        prompt = (
            f"Tarefa original do usuário:\n{state['task']}\n\n"
            f"Resultados das subtarefas (já coletados e validados):\n{subtask_results}\n\n"
            "INSTRUÇÕES IMPORTANTES:\n"
            "- Os resultados acima já foram obtidos por agentes que executaram buscas "
            "reais na web e/ou processaram dados fornecidos. Trate-os como informação "
            "real e atual, mesmo que mencionem datas ou eventos posteriores à sua data "
            "de treinamento — sua data de treinamento não é relevante aqui, pois esses "
            "dados vieram de fontes externas coletadas agora, não da sua memória.\n"
            "- NÃO questione se as informações são \"impossíveis\" ou \"ainda não "
            "aconteceram\" por causa do seu conhecimento de corte. NÃO adicione avisos "
            "do tipo \"isto é uma projeção/simulação\".\n"
            "- NÃO invente, simule ou substitua nenhuma informação. NÃO adicione nomes "
            "de produtos, empresas, datas específicas, percentuais ou citações que não "
            "estejam já presentes nos resultados das subtarefas acima — mesmo que "
            "pareçam plausíveis. Um relatório mais curto e fiel é sempre melhor que um "
            "relatório longo com detalhes inventados.\n"
            "- IMPORTANTE — use TUDO que houver de real: se APENAS uma parte de uma "
            "subtarefa não encontrou dados para um item específico (ex: uma empresa "
            "sem resultado dentro de uma lista de várias), isso NÃO invalida o restante. "
            "Escreva o melhor relatório possível com todo o conteúdo real disponível nas "
            "subtarefas, e mencione a ausência apenas daquele item específico, nunca do "
            "conjunto todo.\n"
            "- SÓ diga que a informação não pôde ser obtida se NENHUMA das subtarefas "
            "abaixo tiver encontrado absolutamente nada de real aproveitável. Se houver "
            "qualquer conteúdo real em qualquer subtarefa, seu relatório final DEVE "
            "usá-lo — nunca responda apenas 'não foi possível compilar' enquanto houver "
            "dado real em qualquer uma das subtarefas.\n"
            "- Sempre que uma subtarefa trouxer um bloco 'Fontes consultadas' (título + "
            "URL), preserve essas referências no relatório final — não descarte URLs "
            "reais que já foram coletadas."
            f"{build_no_invention_rules(state['task'])}\n\n"
            "Consolide os resultados acima em uma resposta final coerente e completa "
            "para o usuário."
        )

        try:
            result = self.caller.call(
                capability="summarize",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2048,
                task_label="delivery_synthesis",
                tier=PREMIUM,
            )
            final_answer = result["content"]
        except Exception as e:
            logger.error(f"[delivery] Erro na síntese: {e}")
            final_answer = subtask_results

        # A síntese final é a única etapa que nunca passava por NENHUM
        # validador (nem o LLM nem a regex determinística) — cada subtarefa
        # podia estar correta individualmente, mas a montagem final podia
        # "completar" a lista com rótulos genéricos (Modelo A/B/C) mesmo
        # quando os nomes reais existiam (ou não) nas subtarefas anteriores.
        # Aplica a mesma checagem determinística usada nas subtarefas e, se
        # detectada, pede uma reescrita corretiva antes de entregar.
        placeholder_issues = _detect_placeholder_enumeration(final_answer)
        if placeholder_issues:
            logger.warning(
                f"[delivery] Placeholders genéricos detectados na síntese final: {placeholder_issues}"
            )
            try:
                fix_result = self.caller.call(
                    capability="summarize",
                    messages=[{
                        "role": "user",
                        "content": (
                            f"O texto abaixo foi rejeitado por conter rótulos genéricos "
                            f"(ex.: 'Modelo A', 'Produto X1/Y2/Z3') em vez de nomes reais.\n\n"
                            f"Problemas detectados:\n" + "\n".join(f"- {i}" for i in placeholder_issues) +
                            "\n\nDados reais das subtarefas (única fonte de verdade permitida):\n"
                            f"{subtask_results[:6000]}\n\n"
                            f"Texto a corrigir:\n{final_answer}\n\n"
                            "Reescreva substituindo cada rótulo genérico pelo nome real "
                            "correspondente encontrado nos dados acima. Se não houver nome "
                            "real disponível para algum item, REMOVA esse item da lista em "
                            "vez de mantê-lo com um placeholder — um relatório com menos "
                            "itens, porém todos reais, é sempre preferível."
                            f"{build_no_invention_rules(state['task'])}"
                        ),
                    }],
                    max_tokens=2048,
                    task_label="delivery_synthesis_fix",
                    tier=PREMIUM,
                )
                final_answer = fix_result["content"]
            except Exception as e:
                logger.error(f"[delivery] Erro na reescrita corretiva de placeholders: {e}")

        final_answer = self._sanitize_unverified_urls(final_answer)

        budget_summary = self.budget.summary()
        total_cost = sum(e.get("cost_usd", 0) for e in exec_log)
        n_handoffs = len(state.get("handoff_log", []))
        n_retries = sum(e.get("retries", 0) for e in exec_log)
        n_failed_val = sum(1 for e in exec_log if not e.get("validation_passed", True))

        # Relatório de execução
        print("\n╔══════════════════════════════════════════════════════════╗")
        print("  RELATÓRIO DE EXECUÇÃO")
        print("╚══════════════════════════════════════════════════════════╝")
        print(f"  Subtarefas executadas : {len(exec_log)}")
        print(f"  Handoffs realizados   : {n_handoffs}")
        print(f"  Retries de validação  : {n_retries}")
        print(f"  Validações reprovadas : {n_failed_val}")
        print(f"  Custo real da sessão  : ${total_cost:.4f}")
        print(f"  Budget restante (dia) : ${budget_summary['remaining_usd']:.4f}")
        print(f"  Plano salvo em        : logs/plans/plan_{plan_data['plan_id']}.json")
        print()

        return {"final_answer": final_answer, "budget_summary": budget_summary}


# ── Factory ──────────────────────────────────────────────────────────────────

def build_darwin(config_path: str = "config/agents.yaml") -> DarwinOrchestrator:
    from darwin.agents.registry import AgentRegistry
    from darwin.budget.manager import TokenBudgetManager
    from darwin.agents.caller import AgentCaller
    from darwin.handoff.manager import HandoffConfig, HandoffManager
    from darwin.planning.planner import ProjectPlanner
    from darwin.validation.validators import ValidatorRegistry

    registry = AgentRegistry(config_path)
    budget = TokenBudgetManager.from_config(config_path)
    caller = AgentCaller(registry, budget, fallback_on_error=True)
    handoff_config = HandoffConfig.from_config(config_path)
    handoff_manager = HandoffManager(handoff_config)
    planner = ProjectPlanner(caller, registry, budget)
    validators = ValidatorRegistry(caller)

    file_tools = get_file_tools("workspace")
    return DarwinOrchestrator(registry, budget, caller, handoff_manager, planner, validators, file_tools)
