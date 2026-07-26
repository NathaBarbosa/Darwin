"""
Darwin Project v2 — Project Planner (GP)

Responsabilidades:
  - Analisar a tarefa do usuário e decompor em subtarefas atômicas
  - Classificar cada subtarefa como paralela ou sequencial (com dependências)
  - Atribuir o melhor agente disponível para cada subtarefa
  - Estimar o custo de cada subtarefa
  - Gerar um plano estruturado para aprovação do usuário
  - Salvar o plano em logs/plan_TIMESTAMP.json
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from darwin.routing.complexity import classify_subtask

logger = logging.getLogger("darwin.planner")

PLAN_LOG_DIR = Path("logs/plans")

ARTIFACT_TYPES = {
    "code":  ["code", "tool_use"],
    "text":  ["summarize", "rewrite", "qa", "classify"],
    "data":  ["structured_output", "reason"],
}

# Capabilities que de fato existem em pelo menos um agente do agents.yaml —
# ver PLANNER_SYSTEM_TEMPLATE abaixo, que lista essas mesmas opções pro GP.
# O modelo às vezes ignora a lista e inventa uma capability parecida (ex.:
# "write" em vez de "rewrite") — como isso nunca é validado, o subtask fica
# com uma capability que NENHUM agente possui, `registry.get_ranked` devolve
# lista vazia, e a subtarefa falha 100% das vezes com
# "[ERRO: nenhum agente para capability 'write']", sem nenhum retry salvar
# (escalar tier não ajuda: o problema não é o tier, é a capability não
# existir). Isso já derrubou silenciosamente subtarefas de relatorio.md e
# README.md numa execução real. `_normalize_capability` corrige/mapeia
# qualquer valor fora da lista antes de montar o Subtask.
_VALID_CAPABILITIES = {
    "reason", "code", "plan", "summarize", "classify",
    "qa", "rewrite", "structured_output", "tool_use",
}

_CAPABILITY_ALIASES = {
    "write": "rewrite", "writing": "rewrite", "draft": "rewrite",
    "drafting": "rewrite", "compose": "rewrite", "composition": "rewrite",
    "generate": "rewrite", "generation": "rewrite", "document": "rewrite",
    "documentation": "rewrite", "report": "rewrite", "redact": "rewrite",
    "redacao": "rewrite", "redação": "rewrite", "escrever": "rewrite",
    "editar": "rewrite", "edit": "rewrite",
    "analyze": "reason", "analysis": "reason", "analise": "reason",
    "análise": "reason", "analisar": "reason",
    "synthesize": "summarize", "synthesis": "summarize",
    "sintetizar": "summarize", "sintese": "summarize", "síntese": "summarize",
    "review": "qa", "revisar": "qa", "validate": "qa", "validation": "qa",
    "validar": "qa", "search": "qa", "research": "qa", "pesquisar": "qa",
    "extract": "structured_output", "extrair": "structured_output",
}


def _normalize_capability(raw: str) -> str:
    """Garante que a capability do subtask seja uma das que algum agente
    realmente tem — nunca deixa passar um valor inventado pelo GP."""
    cap = (raw or "").strip().lower()
    if cap in _VALID_CAPABILITIES:
        return cap
    mapped = _CAPABILITY_ALIASES.get(cap)
    if mapped:
        logger.warning(
            f"[planner] capability inválida '{raw}' do GP mapeada para '{mapped}'"
        )
        return mapped
    logger.warning(
        f"[planner] capability desconhecida '{raw}' do GP — nenhum alias "
        f"encontrado, usando fallback 'qa' (a única capability presente em "
        f"todos os agentes do registro)."
    )
    return "qa"

PLANNER_SYSTEM_TEMPLATE = """Você é o gerente de projetos (GP) do Darwin, um orquestrador de agentes de IA.

DATA ATUAL REAL: {current_date} (use isso, não o ano do seu conhecimento de treinamento,
que pode estar desatualizado — você não tem como saber "hoje" sozinho).

Dada uma tarefa do usuário, produza um plano de projeto estruturado.

Para cada subtarefa, defina:
- description: o que deve ser feito (claro e atômico)
- capability: qual capability do agente é necessária
  (options: reason, code, plan, summarize, classify, qa, rewrite, structured_output, tool_use)
- artifact_type: tipo do artefato produzido (code, text, data)
- needs_web_search: true se essa subtarefa PRECISA de uma busca real na internet
  (ex: obter notícias, dados, preços, eventos atuais ou qualquer informação que
  possa ter mudado após o treinamento do modelo). false se a subtarefa é apenas
  raciocínio, síntese, escrita ou reorganização de conteúdo já disponível.
- search_query: se needs_web_search=true, a query de busca objetiva a ser usada
  (ex: "notícias inteligência artificial {current_year}"). Caso contrário, "".

REGRA IMPORTANTE SOBRE FORMATO DA search_query (evitar buscas lentas/travadas):
- NUNCA use operadores de motor de busca como `site:algum.com OR site:outro.com`,
  `OR`, `AND`, aspas de frase exata em excesso, ou encadear vários `site:` num só
  termo. O buscador por trás do Darwin varre vários motores (google, bing, yahoo,
  brave, mojeek, startpage, yandex, duckduckgo) e nem todos entendem esses
  operadores da mesma forma — uma query com 4+ `site:` encadeados costuma ser
  rejeitada (429) ou travar em timeout em cada motor, um atrás do outro,
  fazendo uma única busca levar minutos em vez de segundos.
- Prefira uma query curta e natural, só com palavras-chave (ex.: "melhores
  celulares até R$ 2200 julho 2026 Brasil"), sem operadores. Se quiser mirar em
  fontes específicas, cite o NOME do site em texto livre (ex.: "TecMundo
  melhores celulares 2026"), não com o operador `site:`.
- Mantenha a search_query enxuta (idealmente até ~10 palavras). Queries longas
  e muito específicas tendem a não bater com nenhum resultado real e ainda
  demoram mais para os motores processarem.

REGRA IMPORTANTE SOBRE O ANO NA search_query:
- Se a tarefa do usuário NÃO especificar um ano/período explícito (ex: "em 2022",
  "na década de 90", "histórico de..."), a search_query DEVE incluir o ano atual real
  ({current_year}), NUNCA um ano anterior vindo do seu conhecimento de treinamento.
  Isso é o erro mais comum: usar "2024" ou outro ano antigo por hábito quando a
  data real é {current_date}. Sempre confira o ano antes de finalizar a query.
- Se a tarefa especificar um ano/período diferente, respeite o que o usuário pediu
  em vez do ano atual.
- Além da search_query, a própria `description` de toda subtarefa com
  needs_web_search=true deve deixar explícito para o agente que vai executá-la que
  ele deve priorizar fontes recentes/publicadas em {current_year} (ou o período que
  o usuário pediu), e não se contentar com fontes antigas quando existirem opções
  mais novas nos resultados de busca. Ex.: "...com base nas fontes mais recentes de
  {current_year} disponíveis nos resultados".
- parallel: true se pode rodar em paralelo com outras, false se depende de resultado anterior
- depends_on: lista de índices (0-based) das subtarefas que devem terminar antes desta
- priority: 1=alta, 2=média, 3=baixa

Regras:
- Máximo 6 subtarefas. Se a tarefa for simples, use 1-2.
- Subtarefas de pesquisa/coleta de dados geralmente são paralelas.
- Subtarefas de síntese/consolidação geralmente dependem das anteriores.
- Subtarefas de validação sempre dependem da subtarefa que produz o artefato.
- Se a tarefa do usuário pede notícias, dados atuais, preços, eventos recentes ou
  qualquer coisa que exija informação do mundo real e atualizada, PELO MENOS uma
  subtarefa deve ter needs_web_search=true com uma search_query concreta. Nunca
  finja ou projete informações que deveriam vir de uma busca real.

Responda APENAS em JSON válido, sem texto antes ou depois:
{{
  "scope": "uma frase descrevendo o escopo geral do projeto",
  "subtasks": [
    {{
      "description": "...",
      "capability": "...",
      "artifact_type": "text|code|data",
      "needs_web_search": false,
      "search_query": "",
      "parallel": true,
      "depends_on": [],
      "priority": 1
    }}
  ]
}}"""


@dataclass
class Subtask:
    index: int
    description: str
    capability: str
    artifact_type: str          # text | code | data
    parallel: bool
    depends_on: list[int]
    priority: int
    needs_web_search: bool = False
    search_query: str = ""
    assigned_agent: str = ""
    estimated_cost_usd: float = 0.0
    # Preenchidos durante a execução
    status: str = "pending"     # pending | running | done | failed | rejected
    result: str = ""
    agent_used: str = ""
    retries: int = 0
    validation_status: str = ""  # passed | failed | skipped


@dataclass
class ProjectPlan:
    task: str
    scope: str
    subtasks: list[Subtask]
    total_estimated_cost_usd: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    plan_id: str = field(default_factory=lambda: datetime.utcnow().strftime("%Y%m%d_%H%M%S"))

    def to_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "created_at": self.created_at,
            "task": self.task,
            "scope": self.scope,
            "total_estimated_cost_usd": self.total_estimated_cost_usd,
            "subtasks": [asdict(s) for s in self.subtasks],
        }

    def save(self) -> Path:
        PLAN_LOG_DIR.mkdir(parents=True, exist_ok=True)
        path = PLAN_LOG_DIR / f"plan_{self.plan_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
        return path

    def display(self) -> str:
        """Formata o plano para exibição no terminal."""
        lines = [
            "",
            "╔══════════════════════════════════════════════════════════╗",
            f"  PLANO DE PROJETO — {self.plan_id}",
            f"  Escopo: {self.scope}",
            "╚══════════════════════════════════════════════════════════╝",
            "",
            f"  {'#':<3} {'Subtarefa':<38} {'Agente':<18} {'Tipo':<6} {'Par.':<5} {'Custo'}",
            "  " + "─" * 80,
        ]
        for s in self.subtasks:
            par = "✓" if s.parallel else "–"
            dep = f" [dep: {s.depends_on}]" if s.depends_on else ""
            desc = s.description[:36] + ".." if len(s.description) > 38 else s.description
            lines.append(
                f"  {s.index+1:<3} {desc:<38} {s.assigned_agent:<18} "
                f"{s.artifact_type:<6} {par:<5} ${s.estimated_cost_usd:.4f}{dep}"
            )
        lines += [
            "  " + "─" * 80,
            f"  Custo total estimado: ${self.total_estimated_cost_usd:.4f}",
            "",
        ]
        return "\n".join(lines)


class ProjectPlanner:
    def __init__(self, caller: Any, registry: Any, budget: Any):
        self.caller = caller
        self.registry = registry
        self.budget = budget

    def create_plan(self, task: str, conversation_context: str = "") -> ProjectPlan:
        """Gera o plano de projeto para uma tarefa.

        `conversation_context` é a janela deslizante da conversa (ver
        darwin/memory/conversation.py) — permite que o plano leve em conta
        o que já foi dito antes (ex.: 'faça o mesmo relatório de novo, mas
        sobre X' só faz sentido se o planner souber o que foi pedido antes).
        """
        logger.info(f"[planner] Criando plano para: {task[:80]}...")

        # Até 2 tentativas: se a 1ª resposta do GP vier com JSON truncado/
        # inválido (ex.: bateu no teto de max_tokens porque o usuário pediu
        # um plano com mais subtarefas na revisão), tenta de novo com um
        # lembrete de brevidade antes de desistir e cair no fallback de
        # 1 subtarefa genérica — é isso que fazia "colocar tudo num agente
        # só" depois de um pedido de revisão: o fallback nunca decompõe a
        # tarefa em várias subtarefas paralelizáveis.
        raw = self._call_gp(task, conversation_context)
        parsed = self._parse_response(raw, task)
        if parsed.get("_fallback"):
            logger.warning("[planner] Retentando geração de plano após falha de parse...")
            raw_retry = self._call_gp(
                task, conversation_context,
                extra_instruction=(
                    "\n\nATENÇÃO: sua última resposta não veio em JSON válido/completo "
                    "(provavelmente foi cortada por exceder o limite de tokens). Desta "
                    "vez, seja mais conciso em cada campo 'description' (máx. ~15 "
                    "palavras) para garantir que o JSON inteiro caiba na resposta, e "
                    "responda APENAS com o objeto JSON, sem nenhum texto antes ou depois."
                ),
            )
            parsed_retry = self._parse_response(raw_retry, task)
            if not parsed_retry.get("_fallback"):
                parsed = parsed_retry

        parsed.pop("_fallback", None)
        plan = self._build_plan(task, parsed)
        self._assign_agents(plan)
        self._estimate_costs(plan)

        path = plan.save()
        logger.info(f"[planner] Plano salvo em {path}")
        return plan

    def _call_gp(
        self, task: str, conversation_context: str = "", extra_instruction: str = ""
    ) -> str:
        now = datetime.now()
        # Nomes de mês em pt-BR para deixar a data inequívoca no prompt
        # (evita ambiguidade dia/mês e reforça que não é uma data "de exemplo").
        meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
                 "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
        current_date_str = f"{now.day} de {meses[now.month - 1]} de {now.year}"
        system_prompt = PLANNER_SYSTEM_TEMPLATE.format(
            current_date=current_date_str, current_year=now.year
        )
        if extra_instruction:
            system_prompt = f"{system_prompt}{extra_instruction}"

        user_prompt = f"Crie um plano de projeto para esta tarefa:\n\n{task}"
        if conversation_context:
            user_prompt = (
                f"{conversation_context}\n\n"
                "IMPORTANTE: o histórico acima é da conversa real com este mesmo "
                "usuário — use-o só para entender referências e contexto (ex.: "
                "'faça o mesmo mas sobre Y'), mas o plano deve ser feito para a "
                "tarefa NOVA abaixo, não para repetir o que já foi discutido.\n\n"
                f"Crie um plano de projeto para esta tarefa:\n\n{task}"
            )

        result = self.caller.call(
            capability="plan",
            messages=[{"role": "user", "content": user_prompt}],
            system=system_prompt,
            # Antes era 1024: um plano com 5-6 subtarefas (cada uma com
            # description, capability, artifact_type, search_query etc.)
            # facilmente ultrapassa isso, e quando o GP é cortado no meio
            # do JSON o parser abaixo falha e cai no fallback de 1
            # subtarefa só — o que concentra TODO o trabalho num único
            # agente, e piorava justamente quando o usuário pedia mais
            # subtarefas/paralelismo numa revisão. 3072 dá folga mesmo
            # para 6 subtarefas detalhadas.
            max_tokens=3072,
            task_label="planner_gp",
        )
        return result["content"]

    def _parse_response(self, raw: str, task: str) -> dict:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        logger.warning("[planner] Falha ao parsear JSON do GP, usando fallback")
        return {
            "scope": task[:80],
            "subtasks": [{"description": task, "capability": "qa",
                          "artifact_type": "text", "parallel": False,
                          "depends_on": [], "priority": 1}],
            # Marcador interno (removido antes de virar plano) avisando
            # create_plan que isto é um fallback de emergência, para que
            # ele tente gerar de novo antes de aceitar esta versão
            # degradada de 1 subtarefa só.
            "_fallback": True,
        }

    def _build_plan(self, task: str, parsed: dict) -> ProjectPlan:
        subtasks = []
        for i, s in enumerate(parsed.get("subtasks", [])):
            subtasks.append(Subtask(
                index=i,
                description=s.get("description", f"Subtarefa {i+1}"),
                capability=_normalize_capability(s.get("capability", "qa")),
                artifact_type=s.get("artifact_type", "text"),
                parallel=s.get("parallel", False),
                depends_on=s.get("depends_on", []),
                priority=s.get("priority", 2),
                needs_web_search=bool(s.get("needs_web_search", False)),
                search_query=s.get("search_query", "") or "",
            ))
        return ProjectPlan(
            task=task,
            scope=parsed.get("scope", task[:80]),
            subtasks=subtasks,
        )

    def _assign_agents(self, plan: ProjectPlan) -> None:
        """Atribui um agente a cada subtarefa, balanceando a carga.

        Antes, este método chamava `registry.get_best(capability)`, que
        ignora o sistema de tiers e SEMPRE devolve o agente de priority=0
        mais barato para aquela capability — sem olhar quantas outras
        subtarefas do MESMO plano já foram atribuídas a ele. Como um único
        agente (groq-gpt-oss-120b) cobre praticamente todas as
        capabilities com priority=0 no tier standard, isso concentrava o
        plano inteiro nesse único agente, mesmo quando várias outras
        opções gratuitas com a mesma capability estavam disponíveis — e
        também deixava a "carga" mostrada no plano dessincronizada do que
        o executor (`darwin/orchestrator/graph.py`) realmente decide, já
        que ele classifica tier + usa `get_ranked` por conta própria.

        Agora: classifica o tier da subtarefa do mesmo jeito que o
        executor (`classify_subtask`), pega o ranking (`get_ranked`) e,
        dentro dos candidatos mais bem ranqueados para aquele tier,
        escolhe o que tiver MENOS subtarefas já atribuídas neste plano —
        só desempatando pelo ranking original (prioridade/custo) entre
        candidatos igualmente ociosos. Isso espalha o trabalho entre os
        agentes livres disponíveis em vez de sempre bater no mesmo.
        """
        load: dict[str, int] = {}
        # Só balanceia entre os N melhores candidatos daquele tier — olhar
        # candidatos ruins demais só pra "distribuir carga" pioraria a
        # qualidade da subtarefa à toa.
        POOL_SIZE = 3

        for subtask in plan.subtasks:
            tier = classify_subtask(
                subtask.description,
                subtask.capability,
                subtask.artifact_type,
                n_dependencies=len(subtask.depends_on),
            )
            candidates = self.registry.get_ranked(subtask.capability, tier=tier)
            if not candidates:
                subtask.assigned_agent = "none"
                continue

            pool = candidates[:POOL_SIZE]
            chosen = min(pool, key=lambda a: (load.get(a.agent_id, 0), pool.index(a)))
            subtask.assigned_agent = chosen.agent_id
            load[chosen.agent_id] = load.get(chosen.agent_id, 0) + 1

    def _estimate_costs(self, plan: ProjectPlan) -> None:
        total = 0.0
        for subtask in plan.subtasks:
            spec = self.registry.get(subtask.assigned_agent)
            if spec:
                # Estimativa conservadora: 500 tokens input, 300 output
                cost = (500 / 1000) * spec.cost_per_1k_input
                cost += (300 / 1000) * spec.cost_per_1k_output
            else:
                cost = 0.0
            subtask.estimated_cost_usd = cost
            total += cost
        plan.total_estimated_cost_usd = total
