"""
Darwin Project v2 — Roteador de Complexidade

Problema que isso resolve: antes, TODA subtarefa (classificar uma frase,
escrever um relatório de 5 páginas, depurar um algoritmo) disputava os
mesmos agentes na mesma ordem de `priority` fixa do agents.yaml. Isso
significa usar o agente "mais forte" (e mais caro/mais raro/mais raciocínio)
pra tarefas triviais, e não sobrar reserva dele pra quando a tarefa
realmente precisa.

Este módulo classifica cada subtarefa em um "tier" ANTES de qualquer
chamada de LLM, usando só heurísticas determinísticas (texto, contagem de
dependências, tipo de artefato) — nunca uma chamada de modelo, porque isso
anularia o próprio objetivo de economizar o agente mais forte.

Tiers (do mais barato/rápido pro mais "forte"):
  ECONOMY  → tarefas curtas e mecânicas: classificar, extrair, formatar,
             reescrever um trecho pequeno, resumir em 1-2 frases.
  STANDARD → a maioria das tarefas: pesquisa, compilação de dados, redação
             de relatório de tamanho médio. É o tier padrão quando nenhum
             sinal aponta claramente pra economy nem pra premium.
  PREMIUM  → tarefas onde modelos fracos historicamente quebram: código
             não-trivial, planejamento/arquitetura, conciliar muitas fontes
             de uma vez, a síntese final do projeto inteiro, e qualquer
             retry após reprovação de validador (ver escalate_tier) — uma
             reprovação é sinal de que o tier atual não deu conta.

Uso (ver darwin/agents/registry.py e darwin/orchestrator/graph.py):
    tier = classify_subtask(descricao, capability, artifact_type, n_deps)
    candidates = registry.get_ranked(capability, tier=tier)
    ...
    tier = escalate_tier(tier)  # se o validador reprovar e for tentar de novo
"""

from __future__ import annotations

import re

ECONOMY = "economy"
STANDARD = "standard"
PREMIUM = "premium"

TIER_ORDER = [ECONOMY, STANDARD, PREMIUM]

# Capabilities que raramente exigem o agente mais forte — trabalho mecânico
# de baixo risco de "quebrar" com um modelo mais simples.
_ECONOMY_CAPABILITIES = {"classify"}

# Sinaliza tarefa complexa o bastante pra justificar o agente premium de
# cara, independente da capability declarada pelo planejador.
_PREMIUM_KEYWORDS = re.compile(
    r"arquitet|otimiz|debug|algoritmo|prova matem|seguran[çc]a|vulnerabilidade|"
    r"an[aá]lise profund|compara[cç][aã]o detalhad|racioc[ií]nio|estrat[eé]gi|"
    r"multi[- ]?etapa|passo a passo complexo|refator|debate|argument|juiz|avalia|judge|evaluat",
    re.IGNORECASE,
)

# Sinaliza tarefa mecânica/simples — comandos diretos e curtos.
_ECONOMY_KEYWORDS = re.compile(
    r"^\s*(liste|formate|traduza|classifique|categorize|extraia|converta|"
    r"normalize|resuma em (uma|1) frase)\b",
    re.IGNORECASE,
)

SHORT_TASK_CHAR_LIMIT = 120
LONG_TASK_CHAR_LIMIT = 600

# Capabilities onde uma descrição longa costuma indicar bastante raciocínio
# em várias etapas (não é só "escreva mais texto", é "resolva algo difícil").
_REASONING_HEAVY_CAPABILITIES = {"code", "plan", "debate"}


def classify_subtask(
    description: str,
    capability: str,
    artifact_type: str = "text",
    n_dependencies: int = 0,
    is_final_synthesis: bool = False,
) -> str:
    """Retorna o tier mínimo recomendado para esta subtarefa.

    Puramente heurístico (regex + contagens) — não faz nenhuma chamada de
    LLM para decidir, senão o próprio custo de classificar anularia a
    economia que o roteamento tenta gerar.
    """
    if is_final_synthesis:
        # Consolida TODAS as subtarefas de uma vez — é onde mais aparece
        # fabricação/placeholder quando o agente é fraco demais pra reter
        # tudo (ver _delivery_node), então sempre entra como premium.
        return PREMIUM

    if _PREMIUM_KEYWORDS.search(description):
        return PREMIUM

    if capability in _REASONING_HEAVY_CAPABILITIES and len(description) > SHORT_TASK_CHAR_LIMIT:
        return PREMIUM

    if n_dependencies >= 3:
        # Precisa conciliar várias fontes/resultados ao mesmo tempo sem
        # perder nem inventar dados — isso é trabalho de conciliação real,
        # não tarefa mecânica.
        return PREMIUM

    if capability in _ECONOMY_CAPABILITIES or _ECONOMY_KEYWORDS.search(description):
        if len(description) <= LONG_TASK_CHAR_LIMIT:
            return ECONOMY

    if len(description) <= SHORT_TASK_CHAR_LIMIT and capability in ("qa", "summarize", "classify", "rewrite"):
        return ECONOMY

    return STANDARD


def escalate_tier(tier: str) -> str:
    """Sobe um nível de tier — chamado quando o validador reprova o
    resultado, já que isso é o sinal mais confiável de que o tier atual não
    deu conta da tarefa (mais confiável do que a classificação inicial, que
    é só heurística de texto)."""
    try:
        idx = TIER_ORDER.index(tier)
    except ValueError:
        idx = TIER_ORDER.index(STANDARD)
    return TIER_ORDER[min(idx + 1, len(TIER_ORDER) - 1)]
