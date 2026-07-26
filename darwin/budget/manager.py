"""
Darwin Project v2 — Token Budget Manager

Responsabilidades:
  - Rastrear tokens consumidos e custo estimado por agente, por sessão e por dia
  - Bloquear chamadas que estouram o budget diário (hard_stop)
  - Emitir warnings quando atingir o percentual configurado
  - Registrar tudo em log estruturado (JSON por linha)

Uso:
    budget = TokenBudgetManager.from_config("config/agents.yaml")
    with budget.track("claude-haiku", estimated_input_tokens=500):
        response = call_model(...)
        budget.record(response.usage.input_tokens, response.usage.output_tokens)
"""

import json
import logging
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from threading import Lock
from typing import Generator

import yaml

logger = logging.getLogger("darwin.budget")


@dataclass
class AgentUsage:
    agent_id: str
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    call_count: int = 0
    error_count: int = 0


@dataclass
class BudgetState:
    date: str = field(default_factory=lambda: str(date.today()))
    daily_spent_usd: float = 0.0
    agents: dict[str, AgentUsage] = field(default_factory=dict)


class BudgetExceededError(Exception):
    """Lançada quando a chamada ultrapassaria o budget configurado."""
    pass


class TokenBudgetManager:
    def __init__(
        self,
        daily_limit_usd: float,
        warn_at_percent: float,
        hard_stop: bool,
        max_cost_per_call_usd: float,
        agent_costs: dict[str, dict],  # {agent_id: {cost_per_1k_input, cost_per_1k_output}}
        log_dir: str = "logs",
    ):
        self.daily_limit_usd = daily_limit_usd
        self.warn_threshold = daily_limit_usd * (warn_at_percent / 100)
        self.hard_stop = hard_stop
        self.max_cost_per_call_usd = max_cost_per_call_usd
        self.agent_costs = agent_costs
        self.log_path = Path(log_dir) / "token_usage.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = Lock()
        self._state = BudgetState()
        self._current_agent: str | None = None
        self._estimated_cost: float = 0.0

    @classmethod
    def from_config(cls, config_path: str) -> "TokenBudgetManager":
        with open(config_path) as f:
            cfg = yaml.safe_load(f)

        agent_costs = {
            agent_id: {
                "cost_per_1k_input": info.get("cost_per_1k_input", 0.0),
                "cost_per_1k_output": info.get("cost_per_1k_output", 0.0),
            }
            for agent_id, info in cfg.get("agents", {}).items()
        }

        budget_cfg = cfg.get("budget", {})
        routing_cfg = cfg.get("routing", {})

        return cls(
            daily_limit_usd=budget_cfg.get("daily_limit_usd", 1.0),
            warn_at_percent=budget_cfg.get("warn_at_percent", 80),
            hard_stop=budget_cfg.get("hard_stop", True),
            max_cost_per_call_usd=routing_cfg.get("max_cost_per_call_usd", 0.05),
            agent_costs=agent_costs,
        )

    def _reset_if_new_day(self) -> None:
        today = str(date.today())
        if self._state.date != today:
            logger.info(f"[budget] Novo dia ({today}), resetando contadores diários.")
            self._state = BudgetState(date=today)

    def estimate_cost(self, agent_id: str, input_tokens: int, output_tokens: int = 0) -> float:
        costs = self.agent_costs.get(agent_id, {})
        cost = (input_tokens / 1000) * costs.get("cost_per_1k_input", 0.0)
        cost += (output_tokens / 1000) * costs.get("cost_per_1k_output", 0.0)
        return cost

    def check_budget(self, agent_id: str, estimated_input_tokens: int) -> None:
        """Verifica se a chamada está dentro do budget. Lança BudgetExceededError se não."""
        with self._lock:
            self._reset_if_new_day()
            estimated = self.estimate_cost(agent_id, estimated_input_tokens, estimated_input_tokens // 2)

            if estimated > self.max_cost_per_call_usd:
                raise BudgetExceededError(
                    f"Custo estimado da chamada (${estimated:.4f}) excede o limite por chamada "
                    f"(${self.max_cost_per_call_usd:.4f}) para o agente '{agent_id}'."
                )

            projected = self._state.daily_spent_usd + estimated
            if self.hard_stop and projected > self.daily_limit_usd:
                raise BudgetExceededError(
                    f"Budget diário esgotado. Gasto: ${self._state.daily_spent_usd:.4f} / "
                    f"${self.daily_limit_usd:.4f}. Chamada para '{agent_id}' bloqueada."
                )

            if projected >= self.warn_threshold and self._state.daily_spent_usd < self.warn_threshold:
                logger.warning(
                    f"[budget] ⚠ Atingiu {self.warn_threshold/self.daily_limit_usd*100:.0f}% do budget "
                    f"diário (${self._state.daily_spent_usd:.4f} / ${self.daily_limit_usd:.4f})"
                )

    @contextmanager
    def track(self, agent_id: str, estimated_input_tokens: int = 500) -> Generator:
        """Context manager: verifica budget antes e registra uso depois."""
        self.check_budget(agent_id, estimated_input_tokens)
        self._current_agent = agent_id
        self._estimated_cost = self.estimate_cost(agent_id, estimated_input_tokens)
        try:
            yield self
        except Exception:
            with self._lock:
                usage = self._state.agents.setdefault(agent_id, AgentUsage(agent_id))
                usage.error_count += 1
            raise

    def record(self, agent_id: str, input_tokens: int, output_tokens: int, task: str = "") -> float:
        """Registra o uso real após uma chamada bem-sucedida."""
        cost = self.estimate_cost(agent_id, input_tokens, output_tokens)
        with self._lock:
            self._reset_if_new_day()
            self._state.daily_spent_usd += cost
            usage = self._state.agents.setdefault(agent_id, AgentUsage(agent_id))
            usage.total_input_tokens += input_tokens
            usage.total_output_tokens += output_tokens
            usage.total_cost_usd += cost
            usage.call_count += 1

        entry = {
            "ts": datetime.utcnow().isoformat(),
            "agent": agent_id,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": round(cost, 6),
            "daily_spent_usd": round(self._state.daily_spent_usd, 6),
            "daily_limit_usd": self.daily_limit_usd,
            "task": task,
        }
        with self.log_path.open("a") as f:
            f.write(json.dumps(entry) + "\n")

        logger.info(
            f"[budget] {agent_id} | in={input_tokens} out={output_tokens} "
            f"cost=${cost:.4f} | dia=${self._state.daily_spent_usd:.4f}/${self.daily_limit_usd:.4f}"
        )
        return cost

    def summary(self) -> dict:
        """Retorna resumo do estado atual do budget."""
        with self._lock:
            self._reset_if_new_day()
            return {
                "date": self._state.date,
                "daily_spent_usd": round(self._state.daily_spent_usd, 6),
                "daily_limit_usd": self.daily_limit_usd,
                "remaining_usd": round(self.daily_limit_usd - self._state.daily_spent_usd, 6),
                "percent_used": round(self._state.daily_spent_usd / self.daily_limit_usd * 100, 1),
                "agents": {
                    aid: {
                        "calls": u.call_count,
                        "errors": u.error_count,
                        "input_tokens": u.total_input_tokens,
                        "output_tokens": u.total_output_tokens,
                        "cost_usd": round(u.total_cost_usd, 6),
                    }
                    for aid, u in self._state.agents.items()
                },
            }
