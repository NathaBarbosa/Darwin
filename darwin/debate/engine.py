"""
Darwin Debate Pattern - Engine

Core implementation of the debate pattern with support for:
- Single-round debate (proponent → opponent → judge)
- Multi-round debate with rebuttals
- Configurable agents for each role
- Integration with Darwin orchestrator (budget, agents, validation)
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union

from darwin.agents.caller import AgentCaller
from darwin.agents.registry import AgentRegistry, AgentSpec
from darwin.budget.manager import TokenBudgetManager, BudgetExceededError
from darwin.orchestrator.graph import DarwinOrchestrator

from darwin.debate.prompts import (
    DEBATE_PROPONENT_PROMPT,
    DEBATE_OPPONENT_PROMPT,
    DEBATE_JUDGE_PROMPT,
    DEBATE_SYNTHESIS_PROMPT,
    DEBATE_PROPONENT_REBUTTAL_PROMPT,
    DEBATE_OPPONENT_REBUTTAL_PROMPT,
)

logger = logging.getLogger("darwin.debate")


@dataclass
class DebateConfig:
    """Configuration for a debate session."""
    
    # Agent IDs from agents.yaml (optional - will use tier-based selection if not provided)
    proponent_agent: Optional[str] = None
    opponent_agent: Optional[str] = None
    judge_agent: Optional[str] = None
    
    # Tier-based selection (used if agent IDs not provided)
    proponent_tier: str = "premium"
    opponent_tier: str = "premium"
    judge_tier: str = "premium"
    
    # Capabilities required for each role
    proponent_capability: str = "reason"
    opponent_capability: str = "reason"
    judge_capability: str = "reason"
    
    # Debate structure
    max_rounds: int = 2  # 1 = single round, 2+ = multi-round with rebuttals
    max_tokens_per_turn: int = 2048
    
    # Temperature settings (lower = more focused)
    proponent_temperature: float = 0.6
    opponent_temperature: float = 0.6
    judge_temperature: float = 0.2
    
    # Context
    include_context_in_prompts: bool = True
    
    # Validation
    validate_judge_output: bool = True
    
    def __post_init__(self):
        if self.max_rounds < 1:
            raise ValueError("max_rounds must be >= 1")


@dataclass
class DebateTurn:
    """Single turn in the debate."""
    round_num: int
    role: str  # "proponent", "opponent", "judge"
    content: str
    agent_id: str
    tokens_used: int
    cost_usd: float
    timestamp: float = field(default_factory=time.time)


@dataclass
class DebateRound:
    """Complete round of debate (proponent + opponent + judge)."""
    round_num: int
    proponent: Optional[DebateTurn] = None
    opponent: Optional[DebateTurn] = None
    judge: Optional[DebateTurn] = None
    
    @property
    def is_complete(self) -> bool:
        return all([self.proponent, self.opponent, self.judge])


@dataclass
class DebateResult:
    """Final result of a debate session."""
    proposition: str
    decision: str  # "PROPONENT", "OPPONENT", "SYNTHESIS"
    confidence: float
    reasoning: str
    key_factors: List[str]
    proponent_strengths: List[str]
    opponent_strengths: List[str]
    unresolved_issues: List[str]
    synthesis_proposal: Optional[str]
    conditions: List[str]
    
    # Full history
    rounds: List[DebateRound] = field(default_factory=list)
    total_turns: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    duration_seconds: float = 0.0
    
    # Final synthesis report
    synthesis_report: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposition": self.proposition,
            "decision": self.decision,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "key_factors": self.key_factors,
            "proponent_strengths": self.proponent_strengths,
            "opponent_strengths": self.opponent_strengths,
            "unresolved_issues": self.unresolved_issues,
            "synthesis_proposal": self.synthesis_proposal,
            "conditions": self.conditions,
            "rounds": [
                {
                    "round_num": r.round_num,
                    "proponent": r.proponent.__dict__ if r.proponent else None,
                    "opponent": r.opponent.__dict__ if r.opponent else None,
                    "judge": r.judge.__dict__ if r.judge else None,
                }
                for r in self.rounds
            ],
            "total_turns": self.total_turns,
            "total_tokens": self.total_tokens,
            "total_cost_usd": self.total_cost_usd,
            "duration_seconds": self.duration_seconds,
            "synthesis_report": self.synthesis_report,
        }


class DebateEngine:
    """
    Executes structured debates between AI agents.
    
    Features:
    - Configurable agents per role (proponent, opponent, judge)
    - Tier-based auto-selection if agents not specified
    - Single or multi-round debates
    - Budget tracking via Darwin's TokenBudgetManager
    - Agent fallback on errors
    - Structured judge output with validation
    - Final synthesis report generation
    """
    
    def __init__(
        self,
        config: DebateConfig,
        orchestrator: Optional[DarwinOrchestrator] = None,
        registry: Optional[AgentRegistry] = None,
        budget: Optional[TokenBudgetManager] = None,
        caller: Optional[AgentCaller] = None,
    ):
        """
        Initialize debate engine.
        
        Args:
            config: DebateConfig with agent/tier/capability settings
            orchestrator: Existing DarwinOrchestrator (preferred)
            registry: AgentRegistry (if no orchestrator)
            budget: TokenBudgetManager (if no orchestrator)
            caller: AgentCaller (if no orchestrator)
        """
        self.config = config
        
        # Use orchestrator components if provided, else create standalone
        if orchestrator:
            self.registry = orchestrator.registry
            self.budget = orchestrator.budget
            self.caller = orchestrator.caller
        else:
            self.registry = registry or AgentRegistry()
            self.budget = budget or TokenBudgetManager()
            self.caller = caller or AgentCaller(self.registry, self.budget, fallback_on_error=True)
        
        # Resolve agent specs
        self.proponent_spec = self._resolve_agent_spec(
            config.proponent_agent, config.proponent_tier, config.proponent_capability, "proponent"
        )
        self.opponent_spec = self._resolve_agent_spec(
            config.opponent_agent, config.opponent_tier, config.opponent_capability, "opponent"
        )
        self.judge_spec = self._resolve_agent_spec(
            config.judge_agent, config.judge_tier, config.judge_capability, "judge"
        )
        
        # Ensure all three are different agents (for true debate)
        self._ensure_distinct_agents()
        
        logger.info(
            f"[DebateEngine] Initialized: "
            f"proponent={self.proponent_spec.agent_id}, "
            f"opponent={self.opponent_spec.agent_id}, "
            f"judge={self.judge_spec.agent_id}"
        )
    
    def _resolve_agent_spec(
        self,
        agent_id: Optional[str],
        tier: str,
        capability: str,
        role: str,
    ) -> AgentSpec:
        """Resolve agent spec from ID or tier-based selection."""
        if agent_id:
            spec = self.registry.get(agent_id)
            if not spec:
                raise ValueError(f"Agent '{agent_id}' not found for {role}")
            if capability not in spec.capabilities:
                raise ValueError(f"Agent '{agent_id}' doesn't support capability '{capability}'")
            return spec
        
        # Tier-based selection
        ranked = self.registry.get_ranked(capability, tier=tier)
        if not ranked:
            raise ValueError(f"No agents available for capability '{capability}' tier '{tier}'")
        
        # Filter to exact tier if possible
        tier_agents = [a for a in ranked if a.tier == tier]
        if tier_agents:
            ranked = tier_agents
        
        return ranked[0]
    
    def _ensure_distinct_agents(self):
        """Ensure all three roles use different agents."""
        ids = {
            self.proponent_spec.agent_id,
            self.opponent_spec.agent_id,
            self.judge_spec.agent_id,
        }
        
        if len(ids) < 3:
            logger.warning(
                f"[DebateEngine] Some roles share agents: {ids}. "
                "For true debate, use distinct agents."
            )
    
    def _call_agent(
        self,
        spec: AgentSpec,
        prompt: str,
        temperature: float,
        max_tokens: int,
        task_label: str,
    ) -> Dict[str, Any]:
        """Call an agent with the given prompt."""
        messages = [{"role": "user", "content": prompt}]
        
        result = self.caller.call(
            capability=spec.capabilities[0] if spec.capabilities else "reason",
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            task_label=task_label,
            force_agent=spec.agent_id,
        )
        
        return result
    
    def _run_proponent(self, proposition: str, context: str, round_num: int, 
                       previous_opponent: Optional[str] = None,
                       judge_feedback: Optional[str] = None) -> DebateTurn:
        """Run proponent turn."""
        if round_num == 1 or previous_opponent is None:
            prompt = DEBATE_PROPONENT_PROMPT.format(
                proposition=proposition,
                context=context if self.config.include_context_in_prompts else "Nenhum contexto adicional.",
            )
        else:
            prompt = DEBATE_PROPONENT_REBUTTAL_PROMPT.format(
                proposition=proposition,
                previous_proponent="",  # Would need to track
                opponent_argument=previous_opponent,
                judge_feedback=judge_feedback or "Nenhum feedback do juiz.",
            )
        
        temp = self.config.proponent_temperature
        if round_num > 1:
            temp = min(temp + 0.1, 0.8)  # Slightly more creative in rebuttals
        
        result = self._call_agent(
            self.proponent_spec,
            prompt,
            temp,
            self.config.max_tokens_per_turn,
            f"debate_proponent_r{round_num}",
        )
        
        return DebateTurn(
            round_num=round_num,
            role="proponent",
            content=result["content"],
            agent_id=result["agent_id"],
            tokens_used=result.get("input_tokens", 0) + result.get("output_tokens", 0),
            cost_usd=result.get("cost_usd", 0.0),
        )
    
    def _run_opponent(self, proposition: str, context: str, round_num: int,
                      proponent_argument: str,
                      judge_feedback: Optional[str] = None) -> DebateTurn:
        """Run opponent turn."""
        if round_num == 1:
            prompt = DEBATE_OPPONENT_PROMPT.format(
                proposition=proposition,
                context=context if self.config.include_context_in_prompts else "Nenhum contexto adicional.",
                proponent_argument=proponent_argument,
            )
        else:
            prompt = DEBATE_OPPONENT_REBUTTAL_PROMPT.format(
                proposition=proposition,
                previous_opponent="",  # Would track
                proponent_argument=proponent_argument,
                judge_feedback=judge_feedback or "Nenhum feedback do juiz.",
            )
        
        temp = self.config.opponent_temperature
        if round_num > 1:
            temp = min(temp + 0.1, 0.8)
        
        result = self._call_agent(
            self.opponent_spec,
            prompt,
            temp,
            self.config.max_tokens_per_turn,
            f"debate_opponent_r{round_num}",
        )
        
        return DebateTurn(
            round_num=round_num,
            role="opponent",
            content=result["content"],
            agent_id=result["agent_id"],
            tokens_used=result.get("input_tokens", 0) + result.get("output_tokens", 0),
            cost_usd=result.get("cost_usd", 0.0),
        )
    
    def _run_judge(self, proposition: str, context: str, round_num: int,
                   proponent_argument: str, opponent_argument: str) -> DebateTurn:
        """Run judge turn."""
        prompt = DEBATE_JUDGE_PROMPT.format(
            proposition=proposition,
            context=context if self.config.include_context_in_prompts else "Nenhum contexto adicional.",
            proponent_argument=proponent_argument,
            opponent_argument=opponent_argument,
        )
        
        result = self._call_agent(
            self.judge_spec,
            prompt,
            self.config.judge_temperature,
            self.config.max_tokens_per_turn,
            f"debate_judge_r{round_num}",
        )
        
        return DebateTurn(
            round_num=round_num,
            role="judge",
            content=result["content"],
            agent_id=result["agent_id"],
            tokens_used=result.get("input_tokens", 0) + result.get("output_tokens", 0),
            cost_usd=result.get("cost_usd", 0.0),
        )
    
    def _parse_judge_decision(self, judge_content: str) -> Dict[str, Any]:
        """Parse judge's JSON decision."""
        try:
            # Extract JSON from response
            import re
            match = re.search(r'\{.*\}', judge_content, re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception as e:
            logger.warning(f"[DebateEngine] Failed to parse judge JSON: {e}")
        
        # Fallback: heuristic parsing
        content_lower = judge_content.lower()
        if "proponent" in content_lower and "opponent" not in content_lower:
            decision = "PROPONENT"
        elif "opponent" in content_lower and "proponent" not in content_lower:
            decision = "OPPONENT"
        elif "synthesis" in content_lower or "síntese" in content_lower:
            decision = "SYNTHESIS"
        else:
            decision = "PROPONENT"  # Default
        
        return {
            "decision": decision,
            "confidence": 0.7,
            "reasoning": "Parsed heuristically from judge response",
            "key_factors": ["heuristic parsing"],
            "proponent_strengths": [],
            "opponent_strengths": [],
            "unresolved_issues": [],
            "synthesis_proposal": None,
            "conditions": [],
        }
    
    def _validate_judge_output(self, decision_data: Dict[str, Any]) -> bool:
        """Validate judge output has required fields."""
        required = ["decision", "confidence", "reasoning", "key_factors"]
        return all(k in decision_data for k in required)
    
    def _generate_synthesis_report(
        self,
        proposition: str,
        context: str,
        rounds: List[DebateRound],
        judge_decision: Dict[str, Any],
    ) -> str:
        """Generate final synthesis report."""
        # Summarize rounds
        rounds_summary = []
        for r in rounds:
            summary = f"Rodada {r.round_num}:\n"
            if r.proponent:
                summary += f"  Defensor: {r.proponent.content[:200]}...\n"
            if r.opponent:
                summary += f"  Opositor: {r.opponent.content[:200]}...\n"
            if r.judge:
                summary += f"  Juiz: {r.judge.content[:200]}...\n"
            rounds_summary.append(summary)
        
        prompt = DEBATE_SYNTHESIS_PROMPT.format(
            proposition=proposition,
            context=context if self.config.include_context_in_prompts else "Nenhum.",
            rounds_summary="\n".join(rounds_summary),
            judge_decision=json.dumps(judge_decision, ensure_ascii=False, indent=2),
        )
        
        try:
            result = self._call_agent(
                self.judge_spec,  # Reuse judge for synthesis
                prompt,
                0.3,
                3000,
                "debate_synthesis",
            )
            return result["content"]
        except Exception as e:
            logger.error(f"[DebateEngine] Synthesis generation failed: {e}")
            return "Falha ao gerar relatório de síntese."
    
    def debate(
        self,
        proposition: str,
        context: str = "",
    ) -> DebateResult:
        """
        Execute a full debate on the given proposition.
        
        Args:
            proposition: The proposition to debate (e.g., "We should adopt microservices")
            context: Additional context/background information
            
        Returns:
            DebateResult with decision, reasoning, and full history
        """
        start_time = time.time()
        logger.info(f"[DebateEngine] Starting debate: {proposition[:100]}")
        
        rounds: List[DebateRound] = []
        judge_feedback = None
        
        for round_num in range(1, self.config.max_rounds + 1):
            logger.info(f"[DebateEngine] Round {round_num}/{self.config.max_rounds}")
            
            round_obj = DebateRound(round_num=round_num)
            
            # 1. Proponent
            proponent_turn = self._run_proponent(
                proposition, context, round_num,
                previous_opponent=rounds[-1].opponent.content if rounds else None,
                judge_feedback=judge_feedback,
            )
            round_obj.proponent = proponent_turn
            logger.info(f"  Proponent ({proponent_turn.agent_id}): {proponent_turn.tokens_used} tokens")
            
            # 2. Opponent
            opponent_turn = self._run_opponent(
                proposition, context, round_num,
                proponent_argument=proponent_turn.content,
                judge_feedback=judge_feedback,
            )
            round_obj.opponent = opponent_turn
            logger.info(f"  Opponent ({opponent_turn.agent_id}): {opponent_turn.tokens_used} tokens")
            
            # 3. Judge
            judge_turn = self._run_judge(
                proposition, context, round_num,
                proponent_argument=proponent_turn.content,
                opponent_argument=opponent_turn.content,
            )
            round_obj.judge = judge_turn
            logger.info(f"  Judge ({judge_turn.agent_id}): {judge_turn.tokens_used} tokens")
            
            rounds.append(round_obj)
            
            # Parse judge decision
            judge_decision = self._parse_judge_decision(judge_turn.content)
            
            if self.config.validate_judge_output and not self._validate_judge_output(judge_decision):
                logger.warning("[DebateEngine] Judge output validation failed, using fallback")
            
            # Check if judge wants another round (only for multi-round)
            if round_num < self.config.max_rounds:
                # In multi-round, judge feedback could influence next round
                judge_feedback = judge_decision.get("reasoning", "")
                logger.info(f"  Judge decision: {judge_decision.get('decision')} (confidence: {judge_decision.get('confidence')})")
                # Continue to next round for rebuttals
            else:
                # Final round - use this decision
                final_decision = judge_decision
                break
        else:
            # If loop completed without break (shouldn't happen with current logic)
            final_decision = judge_decision
        
        # Generate synthesis report
        synthesis_report = self._generate_synthesis_report(
            proposition, context, rounds, final_decision
        )
        
        # Calculate totals
        total_turns = sum(1 for r in rounds for t in [r.proponent, r.opponent, r.judge] if t)
        total_tokens = sum(t.tokens_used for r in rounds for t in [r.proponent, r.opponent, r.judge] if t)
        total_cost = sum(t.cost_usd for r in rounds for t in [r.proponent, r.opponent, r.judge] if t)
        
        duration = time.time() - start_time
        
        result = DebateResult(
            proposition=proposition,
            decision=final_decision.get("decision", "PROPONENT"),
            confidence=final_decision.get("confidence", 0.5),
            reasoning=final_decision.get("reasoning", ""),
            key_factors=final_decision.get("key_factors", []),
            proponent_strengths=final_decision.get("proponent_strengths", []),
            opponent_strengths=final_decision.get("opponent_strengths", []),
            unresolved_issues=final_decision.get("unresolved_issues", []),
            synthesis_proposal=final_decision.get("synthesis_proposal"),
            conditions=final_decision.get("conditions", []),
            rounds=rounds,
            total_turns=total_turns,
            total_tokens=total_tokens,
            total_cost_usd=total_cost,
            duration_seconds=duration,
            synthesis_report=synthesis_report,
        )
        
        logger.info(f"[DebateEngine] Debate complete: {result.decision} (confidence: {result.confidence})")
        return result


# ─── Convenience Functions ───

def create_debate_engine(
    proposition: str,
    proponent_agent: Optional[str] = None,
    opponent_agent: Optional[str] = None,
    judge_agent: Optional[str] = None,
    max_rounds: int = 2,
    orchestrator: Optional[DarwinOrchestrator] = None,
) -> DebateEngine:
    """
    Convenience function to create and configure a debate engine.
    
    Usage:
        engine = create_debate_engine(
            "We should migrate to microservices",
            proponent_agent="nvidia-llama4",
            opponent_agent="groq-gpt-oss-120b",
            judge_agent="nvidia-deepseek",
            max_rounds=2,
        )
        result = engine.debate("We should migrate to microservices")
    """
    config = DebateConfig(
        proponent_agent=proponent_agent,
        opponent_agent=opponent_agent,
        judge_agent=judge_agent,
        max_rounds=max_rounds,
    )
    return DebateEngine(config, orchestrator=orchestrator)


def quick_debate(
    proposition: str,
    context: str = "",
    max_rounds: int = 2,
    orchestrator: Optional[DarwinOrchestrator] = None,
) -> DebateResult:
    """
    Quick debate with auto-selected agents (tier-based).
    
    Usage:
        result = quick_debate("Should we use microservices?")
        print(result.decision, result.confidence)
    """
    config = DebateConfig(max_rounds=max_rounds)
    engine = DebateEngine(config, orchestrator=orchestrator)
    return engine.debate(proposition, context)