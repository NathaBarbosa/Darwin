"""
Darwin Project v2 — Agent Caller

Interface unificada para chamar qualquer agente registrado.
Providers suportados: Gemini, Groq, NVIDIA NIM, Anthropic, OpenAI, Ollama.

Variáveis de ambiente necessárias (só as dos providers que você usar):
    GEMINI_API_KEY     → console.cloud.google.com ou aistudio.google.com
    GROQ_API_KEY       → console.groq.com
    NVIDIA_API_KEY     → build.nvidia.com  (começa com nvapi-...)
    ANTHROPIC_API_KEY  → console.anthropic.com
    OPENAI_API_KEY     → platform.openai.com
"""

from __future__ import annotations

import logging
import os
from typing import Any

from darwin.agents.registry import AgentRegistry, AgentSpec
from darwin.budget.manager import BudgetExceededError, TokenBudgetManager

logger = logging.getLogger("darwin.caller")


class AgentCaller:
    def __init__(self, registry: AgentRegistry, budget: TokenBudgetManager, fallback_on_error: bool = True):
        self.registry = registry
        self.budget = budget
        self.fallback_on_error = fallback_on_error

    def call(
        self,
        capability: str,
        messages: list[dict],
        system: str = "",
        max_tokens: int = 1024,
        task_label: str = "",
        force_agent: str | None = None,
        tier: str | None = None,
    ) -> dict[str, Any]:
        if force_agent:
            spec = self.registry.get(force_agent)
            if not spec:
                raise ValueError(f"Agente '{force_agent}' não encontrado no registro.")
            candidates = [spec]
        else:
            candidates = self.registry.get_ranked(capability, tier=tier)
            if not candidates:
                raise ValueError(f"Nenhum agente disponível para capability '{capability}'.")

        last_error: Exception | None = None
        tried: list[str] = []

        for spec in candidates:
            try:
                self.budget.check_budget(spec.agent_id, estimated_input_tokens=self._estimate_tokens(messages))
            except BudgetExceededError as e:
                if spec.cost_per_1k_input == 0.0:
                    pass
                else:
                    tried.append(spec.agent_id)
                    last_error = e
                    if not self.fallback_on_error:
                        raise
                    continue

            try:
                result = self._dispatch(spec, messages, system, max_tokens)
                cost = self.budget.record(
                    spec.agent_id,
                    result["input_tokens"],
                    result["output_tokens"],
                    task=task_label,
                )
                result["cost_usd"] = cost
                result["agent_id"] = spec.agent_id
                return result

            except BudgetExceededError:
                raise
            except Exception as e:
                logger.error(f"[caller] Erro em '{spec.agent_id}': {e}")
                tried.append(spec.agent_id)
                last_error = e
                if not self.fallback_on_error:
                    raise
                logger.info(f"[caller] Tentando próximo agente (tentados: {tried})...")
                continue

        raise RuntimeError(
            f"Todos os agentes para capability '{capability}' falharam. "
            f"Tentados: {tried}. Último erro: {last_error}"
        )

    def _estimate_tokens(self, messages: list[dict]) -> int:
        total_chars = sum(len(str(m.get("content", ""))) for m in messages)
        return max(100, total_chars // 4)

    def _dispatch(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        dispatch = {
            "gemini":    self._call_gemini,
            "groq":      self._call_groq,
            "nvidia":    self._call_nvidia,
            "cerebras":  self._call_cerebras,
            "mistral":   self._call_mistral,
            "openrouter": self._call_openrouter,
            "anthropic": self._call_anthropic,
            "openai":    self._call_openai,
            "ollama":    self._call_ollama,
        }
        fn = dispatch.get(spec.provider)
        if not fn:
            raise ValueError(
                f"Provider '{spec.provider}' não suportado. "
                f"Providers disponíveis: {list(dispatch.keys())}"
            )
        return fn(spec, messages, system, max_tokens)

    # ── Gemini ────────────────────────────────────────────────────────────────
    def _call_gemini(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        import google.generativeai as genai
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])

        model = genai.GenerativeModel(
            model_name=spec.model,
            system_instruction=system or None,
        )

        # Converte para o formato do Gemini (user/model em vez de user/assistant)
        history = []
        last_user = None
        for msg in messages[:-1]:
            role = "model" if msg["role"] == "assistant" else "user"
            history.append({"role": role, "parts": [msg["content"]]})

        last_msg = messages[-1]["content"] if messages else ""
        chat = model.start_chat(history=history)
        resp = chat.send_message(last_msg, generation_config={"max_output_tokens": max_tokens})

        content = resp.text
        # Gemini retorna usage em candidates[0].token_count (API v1beta)
        try:
            input_tokens = resp.usage_metadata.prompt_token_count
            output_tokens = resp.usage_metadata.candidates_token_count
        except Exception:
            input_tokens = self._estimate_tokens(messages)
            output_tokens = len(content) // 4

        return {"content": content, "input_tokens": input_tokens, "output_tokens": output_tokens}

    # ── Groq ──────────────────────────────────────────────────────────────────
    def _call_groq(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from groq import Groq
        client = Groq(api_key=os.environ["GROQ_API_KEY"])

        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(
            model=spec.model,
            messages=all_messages,
            max_tokens=max_tokens,
        )
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }

    # ── NVIDIA NIM (compatível com OpenAI SDK) ────────────────────────────────
    def _call_nvidia(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from openai import OpenAI
        client = OpenAI(
            api_key=os.environ["NVIDIA_API_KEY"],
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=30.0,      # timeout por requisição (segundos)
            max_retries=1,     # 1 retry automático da lib antes de lançar erro
        )
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(
            model=spec.model,
            messages=all_messages,
            max_tokens=max_tokens,
        )
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }


    # ── Cerebras (OpenAI-compatible, 1M tokens/dia gratuito) ─────────────────
    def _call_cerebras(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from openai import OpenAI
        client = OpenAI(
            api_key=os.environ["CEREBRAS_API_KEY"],
            base_url="https://api.cerebras.ai/v1",
            timeout=30.0,
            max_retries=1,
        )
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(model=spec.model, messages=all_messages, max_tokens=max_tokens)
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }

    # ── Mistral (OpenAI-compatible, ~1B tokens/mês gratuito) ─────────────────
    def _call_mistral(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from openai import OpenAI
        client = OpenAI(
            api_key=os.environ["MISTRAL_API_KEY"],
            base_url="https://api.mistral.ai/v1",
            timeout=30.0,
            max_retries=1,
        )
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(model=spec.model, messages=all_messages, max_tokens=max_tokens)
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }

    # ── OpenRouter (OpenAI-compatible, 30+ modelos gratuitos) ────────────────
    def _call_openrouter(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from openai import OpenAI
        client = OpenAI(
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api/v1",
            timeout=30.0,
            max_retries=1,
        )
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(model=spec.model, messages=all_messages, max_tokens=max_tokens)
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }

    # ── Anthropic ─────────────────────────────────────────────────────────────
    def _call_anthropic(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        kwargs = dict(model=spec.model, max_tokens=max_tokens, messages=messages)
        if system:
            kwargs["system"] = system
        resp = client.messages.create(**kwargs)
        return {
            "content": resp.content[0].text,
            "input_tokens": resp.usage.input_tokens,
            "output_tokens": resp.usage.output_tokens,
        }

    # ── OpenAI ────────────────────────────────────────────────────────────────
    def _call_openai(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = client.chat.completions.create(model=spec.model, messages=all_messages, max_tokens=max_tokens)
        return {
            "content": resp.choices[0].message.content,
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
        }

    # ── Ollama (local) ────────────────────────────────────────────────────────
    def _call_ollama(self, spec: AgentSpec, messages: list[dict], system: str, max_tokens: int) -> dict:
        import requests
        base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        all_messages = ([{"role": "system", "content": system}] if system else []) + messages
        resp = requests.post(
            f"{base_url}/api/chat",
            json={"model": spec.model, "messages": all_messages, "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["message"]["content"]
        input_tokens = data.get("prompt_eval_count", self._estimate_tokens(all_messages))
        output_tokens = data.get("eval_count", len(content) // 4)
        return {"content": content, "input_tokens": input_tokens, "output_tokens": output_tokens}
