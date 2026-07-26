"""
Darwin Project v2 — Handoff Manager

Responsabilidades:
  - Monitorar se uma subtarefa está se aproximando dos limites configurados
    (custo, contexto, tempo)
  - Quando um limite é atingido, solicitar ao próprio agente que gere um
    resumo comprimido do estado atual (o que foi feito, o que falta, decisões
    tomadas, contexto indispensável para continuar)
  - Registrar no log que aquela sessão foi esgotada e qual agente assumiu
  - Devolver o contexto comprimido para o executor continuar com o próximo agente

O orquestrador (graph.py) vê o handoff como um evento registrado no estado,
não como uma interrupção — a subtarefa continua, agora com outro agente.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger("darwin.handoff")

HANDOFF_LOG_PATH = Path("logs/handoff.jsonl")


class HandoffReason(str, Enum):
    COST_LIMIT = "cost_limit"
    CONTEXT_LIMIT = "context_limit"
    TIME_LIMIT = "time_limit"


HANDOFF_SUMMARY_PROMPT = """Você está sendo substituído por outro agente para continuar esta tarefa.
Antes de encerrar, gere um resumo compacto para o agente que vai assumir.

O resumo deve conter APENAS:
1. O que já foi feito (bullets curtos)
2. O que ainda falta fazer (bullets curtos)
3. Decisões importantes já tomadas
4. Informações indispensáveis para continuar (dados, variáveis, restrições)

Seja extremamente conciso — cada palavra conta, pois esse resumo será o contexto inicial do próximo agente.
Não inclua explicações, introduções ou conclusões. Só o essencial para continuar.

Tarefa original: {task}

Histórico desta sessão:
{history}"""


@dataclass
class HandoffConfig:
    cost_per_subtask_usd: float = 0.02
    context_window_percent: float = 75.0
    max_subtask_seconds: float = 120.0
    compressor_agent: str = ""

    @classmethod
    def from_config(cls, config_path: str) -> "HandoffConfig":
        with open(config_path) as f:
            cfg = yaml.safe_load(f)
        hcfg = cfg.get("handoff", {})
        return cls(
            cost_per_subtask_usd=hcfg.get("cost_per_subtask_usd", 0.02),
            context_window_percent=hcfg.get("context_window_percent", 75.0),
            max_subtask_seconds=hcfg.get("max_subtask_seconds", 120.0),
            compressor_agent=hcfg.get("compressor_agent", ""),
        )


@dataclass
class SubtaskSession:
    """Rastreia o estado de uma subtarefa em execução para detectar quando fazer handoff."""
    agent_id: str
    task: str
    capability: str
    messages: list[dict] = field(default_factory=list)
    cost_usd: float = 0.0
    tokens_used: int = 0
    context_window: int = 8000
    started_at: float = field(default_factory=time.time)

    def elapsed_seconds(self) -> float:
        return time.time() - self.started_at

    def context_percent_used(self) -> float:
        return (self.tokens_used / self.context_window) * 100 if self.context_window > 0 else 0.0

    def add_turn(self, role: str, content: str, cost: float = 0.0, tokens: int = 0) -> None:
        self.messages.append({"role": role, "content": content})
        self.cost_usd += cost
        self.tokens_used += tokens

    def history_text(self) -> str:
        """Formata o histórico de mensagens de forma compacta para o prompt de resumo."""
        lines = []
        for msg in self.messages:
            role = "Agente" if msg["role"] == "assistant" else "Sistema/Usuário"
            # Trunca mensagens muito longas para não explodir o prompt de resumo
            content = msg["content"]
            if len(content) > 800:
                content = content[:800] + "... [truncado]"
            lines.append(f"[{role}]: {content}")
        return "\n".join(lines)


@dataclass
class HandoffEvent:
    """Registro de um handoff ocorrido — vai para o log e para o estado do grafo."""
    subtask_description: str
    reason: HandoffReason
    from_agent: str
    to_agent: str
    cost_before_handoff_usd: float
    tokens_before_handoff: int
    elapsed_seconds: float
    compressed_context: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "event": "handoff",
            "reason": self.reason.value,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "subtask": self.subtask_description[:120],
            "cost_before_usd": round(self.cost_before_handoff_usd, 6),
            "tokens_before": self.tokens_before_handoff,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "compressed_context_chars": len(self.compressed_context),
        }


class HandoffManager:
    def __init__(self, config: HandoffConfig):
        self.config = config
        HANDOFF_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    def should_handoff(self, session: SubtaskSession) -> HandoffReason | None:
        """
        Verifica se algum limite foi atingido.
        Retorna o motivo do handoff, ou None se ainda está dentro dos limites.
        """
        if (self.config.cost_per_subtask_usd > 0
                and session.cost_usd >= self.config.cost_per_subtask_usd):
            return HandoffReason.COST_LIMIT

        if (self.config.context_window_percent > 0
                and session.context_percent_used() >= self.config.context_window_percent):
            return HandoffReason.CONTEXT_LIMIT

        if (self.config.max_subtask_seconds > 0
                and session.elapsed_seconds() >= self.config.max_subtask_seconds):
            return HandoffReason.TIME_LIMIT

        return None

    def request_summary(self, session: SubtaskSession, caller: Any) -> str:
        """
        Solicita ao próprio agente esgotado que gere um resumo comprimido
        do estado atual — o que foi feito, o que falta, o que é indispensável.
        """
        logger.info(
            f"[handoff] Solicitando resumo ao agente '{session.agent_id}' "
            f"(custo acumulado=${session.cost_usd:.4f}, "
            f"contexto={session.context_percent_used():.0f}%, "
            f"tempo={session.elapsed_seconds():.0f}s)"
        )

        summary_prompt = HANDOFF_SUMMARY_PROMPT.format(
            task=session.task,
            history=session.history_text(),
        )

        # Usa o compressor configurado, ou o próprio agente esgotado
        agent_to_use = self.config.compressor_agent or session.agent_id

        try:
            result = caller.call(
                capability="summarize",
                messages=[{"role": "user", "content": summary_prompt}],
                max_tokens=512,      # comprimido = curto por definição
                task_label="handoff_summary",
                force_agent=agent_to_use,
            )
            compressed = result["content"]
            logger.info(
                f"[handoff] Resumo gerado por '{agent_to_use}': "
                f"{len(compressed)} chars, "
                f"custo=${result.get('cost_usd', 0):.4f}"
            )
            return compressed

        except Exception as e:
            # Se o resumo falhar (ex: budget esgotado), monta um resumo mínimo
            # a partir do histórico sem chamar nenhum modelo
            logger.warning(f"[handoff] Falha ao gerar resumo via modelo: {e}. Usando fallback textual.")
            return self._fallback_summary(session)

    def _fallback_summary(self, session: SubtaskSession) -> str:
        """Resumo de emergência gerado sem chamar nenhum modelo — usado se o budget esgotou totalmente."""
        lines = [
            f"[HANDOFF FALLBACK — resumo automático]",
            f"Tarefa: {session.task}",
            f"Sessão encerrada após ${session.cost_usd:.4f} / {session.tokens_used} tokens / {session.elapsed_seconds():.0f}s",
            "",
            "Últimas mensagens do agente:",
        ]
        for msg in session.messages[-3:]:   # só as últimas 3 mensagens
            role = "Agente" if msg["role"] == "assistant" else "User"
            content = msg["content"][:300] + ("..." if len(msg["content"]) > 300 else "")
            lines.append(f"[{role}]: {content}")
        return "\n".join(lines)

    def execute_handoff(
        self,
        session: SubtaskSession,
        reason: HandoffReason,
        next_agent_id: str,
        caller: Any,
    ) -> HandoffEvent:
        """
        Executa o handoff completo:
        1. Solicita resumo ao agente esgotado
        2. Registra o evento no log
        3. Retorna o HandoffEvent com o contexto comprimido
        """
        compressed_context = self.request_summary(session, caller)

        event = HandoffEvent(
            subtask_description=session.task,
            reason=reason,
            from_agent=session.agent_id,
            to_agent=next_agent_id,
            cost_before_handoff_usd=session.cost_usd,
            tokens_before_handoff=session.tokens_used,
            elapsed_seconds=session.elapsed_seconds(),
            compressed_context=compressed_context,
        )

        self._log_event(event)

        logger.warning(
            f"[handoff] ⚡ Sessão esgotada | "
            f"motivo={reason.value} | "
            f"{session.agent_id} → {next_agent_id} | "
            f"custo=${session.cost_usd:.4f} | "
            f"tokens={session.tokens_used}"
        )

        return event

    def _log_event(self, event: HandoffEvent) -> None:
        with HANDOFF_LOG_PATH.open("a") as f:
            f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")


def build_continuation_messages(
    original_task: str,
    compressed_context: str,
) -> list[dict]:
    """
    Monta as mensagens iniciais para o agente que assumiu o handoff.
    O prompt minimiza tokens: só o contexto essencial + instrução de continuidade.
    """
    content = (
        f"Você está assumindo uma tarefa de outro agente que atingiu seu limite de sessão.\n\n"
        f"TAREFA ORIGINAL:\n{original_task}\n\n"
        f"CONTEXTO DO AGENTE ANTERIOR (resumo comprimido):\n{compressed_context}\n\n"
        f"Continue de onde o agente anterior parou. "
        f"Não repita o que já foi feito. Foque no que ainda falta."
    )
    return [{"role": "user", "content": content}]
