"""
Darwin Project v2 — Agent Registry

Carrega agents.yaml e expõe:
  - registry.get_best(capability) → agente mais barato/prioritário que tem aquela capability
  - registry.get(agent_id)        → agente específico por ID
  - registry.all()                → lista completa de agentes disponíveis
  - registry.get_ranked(capability, tier=...) → lista ordenada; se `tier` for
    passado, agentes desse tier vêm primeiro (ver darwin.routing.complexity)
    — mas NENHUM candidato é removido, o tier só muda a ORDEM de tentativa,
    então o fallback continua cobrindo todos os agentes daquela capability.

Para adicionar um agente em runtime (sem reiniciar):
    registry.reload()  → relê o YAML e atualiza o registro
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import yaml

from darwin.routing.complexity import TIER_ORDER, STANDARD

logger = logging.getLogger("darwin.registry")


@dataclass
class AgentSpec:
    agent_id: str
    provider: str           # anthropic | openai | ollama | google | ...
    model: str
    capabilities: list[str]
    cost_per_1k_input: float
    cost_per_1k_output: float
    context_window: int
    priority: int           # 0 = mais preferido
    # economy | standard | premium — ver darwin.routing.complexity. Não
    # confundir com `priority`: priority é o desempate DENTRO de um tier
    # (ou o fallback geral quando nenhum tier é pedido); tier é usado para
    # reservar os agentes mais fortes só para tarefas que precisam deles.
    tier: str = STANDARD


class AgentRegistry:
    def __init__(self, config_path: str = "config/agents.yaml"):
        self.config_path = Path(config_path)
        self._agents: dict[str, AgentSpec] = {}
        self._routing: dict = {}
        self.reload()

    def reload(self) -> None:
        """Relê o YAML — pode ser chamado em runtime para pegar novos agentes."""
        with open(self.config_path) as f:
            cfg = yaml.safe_load(f)

        self._routing = cfg.get("routing", {})
        prefer_local = self._routing.get("prefer_local", True)

        self._agents = {}
        for agent_id, info in cfg.get("agents", {}).items():
            tier = info.get("tier", STANDARD)
            if tier not in TIER_ORDER:
                logger.warning(
                    f"[registry] Agente '{agent_id}' tem tier inválido '{tier}', "
                    f"usando '{STANDARD}'."
                )
                tier = STANDARD
            self._agents[agent_id] = AgentSpec(
                agent_id=agent_id,
                provider=info["provider"],
                model=info["model"],
                capabilities=info.get("capabilities", []),
                cost_per_1k_input=info.get("cost_per_1k_input", 0.0),
                cost_per_1k_output=info.get("cost_per_1k_output", 0.0),
                context_window=info.get("context_window", 8000),
                priority=info.get("priority", 99),
                tier=tier,
            )

        logger.info(f"[registry] {len(self._agents)} agentes carregados de {self.config_path}")

    def get(self, agent_id: str) -> AgentSpec | None:
        return self._agents.get(agent_id)

    def all(self) -> list[AgentSpec]:
        return list(self._agents.values())

    def get_best(
        self,
        capability: str,
        exclude: list[str] | None = None,
        require_provider: str | None = None,
    ) -> AgentSpec | None:
        """
        Seleciona o melhor agente para uma capability:
        1. Filtra por capability e, se pedido, por provider
        2. Ordena por: locais primeiro (se prefer_local), depois por priority, depois por custo
        """
        exclude = exclude or []
        candidates = [
            a for a in self._agents.values()
            if capability in a.capabilities
            and a.agent_id not in exclude
            and (require_provider is None or a.provider == require_provider)
        ]

        if not candidates:
            return None

        prefer_local = self._routing.get("prefer_local", True)

        def sort_key(a: AgentSpec):
            is_local = 1 if (prefer_local and a.provider == "ollama") else 0
            avg_cost = (a.cost_per_1k_input + a.cost_per_1k_output) / 2
            return (-is_local, a.priority, avg_cost)

        candidates.sort(key=sort_key)
        best = candidates[0]
        logger.debug(
            f"[registry] capability='{capability}' → '{best.agent_id}' "
            f"(provider={best.provider}, priority={best.priority})"
        )
        return best

    def get_ranked(self, capability: str, tier: str | None = None) -> list[AgentSpec]:
        """Retorna todos os agentes com aquela capability, ordenados por preferência.

        Se `tier` for informado, os agentes daquele tier exato vêm primeiro
        (ordenados entre si pelo critério de sempre: local > priority >
        custo). Quando não há candidato exato daquele tier, prefere um tier
        ACIMA (mais forte) do que um tier ABAIXO (mais fraco) — é melhor
        gastar um agente forte de sobra do que arriscar um fraco demais
        numa tarefa que precisava de mais tier. Nenhum candidato é
        removido: isto só reordena a lista de fallback, nunca a encolhe.
        """
        candidates = [a for a in self._agents.values() if capability in a.capabilities]
        prefer_local = self._routing.get("prefer_local", True)

        def base_sort_key(a: AgentSpec):
            is_local = 1 if (prefer_local and a.provider == "ollama") else 0
            avg_cost = (a.cost_per_1k_input + a.cost_per_1k_output) / 2
            return (-is_local, a.priority, avg_cost)

        if tier is None:
            return sorted(candidates, key=base_sort_key)

        try:
            target_idx = TIER_ORDER.index(tier)
        except ValueError:
            target_idx = TIER_ORDER.index(STANDARD)

        def tier_distance(a: AgentSpec) -> tuple[int, int]:
            try:
                a_idx = TIER_ORDER.index(a.tier)
            except ValueError:
                a_idx = TIER_ORDER.index(STANDARD)
            if a_idx == target_idx:
                return (0, 0)
            elif a_idx > target_idx:
                return (1, a_idx - target_idx)   # tier acima: penalidade leve
            else:
                return (2, target_idx - a_idx)    # tier abaixo: penalidade maior

        ranked = sorted(candidates, key=lambda a: (tier_distance(a), base_sort_key(a)))
        logger.debug(
            f"[registry] capability='{capability}' tier='{tier}' → "
            f"{[a.agent_id for a in ranked[:3]]}..."
        )
        return ranked

    def summary(self) -> str:
        lines = [f"{'ID':<20} {'Provider':<12} {'Tier':<10} {'Capabilities':<45} {'$/1k in':<10}"]
        lines.append("-" * 105)
        for a in sorted(self._agents.values(), key=lambda x: (x.priority, x.cost_per_1k_input)):
            caps = ", ".join(a.capabilities)
            lines.append(f"{a.agent_id:<20} {a.provider:<12} {a.tier:<10} {caps:<45} {a.cost_per_1k_input:<10.5f}")
        return "\n".join(lines)
