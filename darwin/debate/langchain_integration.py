"""
Darwin Debate Pattern - LangChain Integration

Exposes the debate pattern as LangChain runnables and tools.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.runnables import Runnable, RunnableConfig, RunnableSerializable
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from darwin.debate.engine import (
    DebateEngine,
    DebateConfig,
    DebateResult,
    create_debate_engine,
    quick_debate,
)


class DebateInput(BaseModel):
    """Input schema for debate runnable."""
    proposition: str = Field(..., description="The proposition to debate")
    context: str = Field(default="", description="Additional context/background")
    max_rounds: int = Field(default=2, description="Number of debate rounds")


class DebateOutput(BaseModel):
    """Output schema for debate runnable."""
    decision: str
    confidence: float
    reasoning: str
    key_factors: List[str]
    proponent_strengths: List[str]
    opponent_strengths: List[str]
    unresolved_issues: List[str]
    synthesis_proposal: Optional[str]
    conditions: List[str]
    synthesis_report: Optional[str]
    total_cost_usd: float
    duration_seconds: float


class DebateRunnable(RunnableSerializable[DebateInput, DebateOutput]):
    """
    LangChain Runnable that executes a structured debate.
    
    Usage:
        ```python
        from darwin.debate.langchain_integration import DebateRunnable
        
        debate = DebateRunnable(
            proponent_agent="nvidia-llama4",
            opponent_agent="groq-gpt-oss-120b",
            judge_agent="nvidia-deepseek",
        )
        
        result = debate.invoke({
            "proposition": "We should adopt microservices architecture",
            "context": "Team of 10, currently monolithic Django app"
        })
        ```
    """
    
    proponent_agent: Optional[str] = None
    opponent_agent: Optional[str] = None
    judge_agent: Optional[str] = None
    max_rounds: int = 2
    config_path: str = "config/agents.yaml"
    
    class Config:
        arbitrary_types_allowed = True
    
    def __init__(
        self,
        proponent_agent: Optional[str] = None,
        opponent_agent: Optional[str] = None,
        judge_agent: Optional[str] = None,
        max_rounds: int = 2,
        config_path: str = "config/agents.yaml",
        **kwargs: Any,
    ):
        super().__init__(
            proponent_agent=proponent_agent,
            opponent_agent=opponent_agent,
            judge_agent=judge_agent,
            max_rounds=max_rounds,
            config_path=config_path,
            **kwargs,
        )
    
    def invoke(
        self,
        input: DebateInput,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> DebateOutput:
        from darwin.orchestrator.graph import build_darwin
        
        darwin = build_darwin(self.config_path)
        
        engine = create_debate_engine(
            proposition=input.proposition,
            proponent_agent=self.proponent_agent,
            opponent_agent=self.opponent_agent,
            judge_agent=self.judge_agent,
            max_rounds=input.max_rounds or self.max_rounds,
            orchestrator=darwin,
        )
        
        result = engine.debate(input.proposition, input.context)
        
        return DebateOutput(
            decision=result.decision,
            confidence=result.confidence,
            reasoning=result.reasoning,
            key_factors=result.key_factors,
            proponent_strengths=result.proponent_strengths,
            opponent_strengths=result.opponent_strengths,
            unresolved_issues=result.unresolved_issues,
            synthesis_proposal=result.synthesis_proposal,
            conditions=result.conditions,
            synthesis_report=result.synthesis_report,
            total_cost_usd=result.total_cost_usd,
            duration_seconds=result.duration_seconds,
        )
    
    async def ainvoke(
        self,
        input: DebateInput,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> DebateOutput:
        return self.invoke(input, config, **kwargs)


# ─── @tool Functions ───

@tool
def darwin_debate(
    proposition: str,
    context: str = "",
    proponent_agent: str = "",
    opponent_agent: str = "",
    judge_agent: str = "",
    max_rounds: int = 2,
    config_path: str = "config/agents.yaml",
) -> str:
    """
    Execute a structured debate between two AI models with a judge.
    
    The debate pattern runs:
    1. Proponent argues FOR the proposition
    2. Opponent argues AGAINST the proposition
    3. Judge evaluates both sides and decides
    
    For multi-round (max_rounds > 1), there are rebuttal rounds.
    
    Args:
        proposition: The proposition to debate (e.g., "We should migrate to microservices")
        context: Additional background context
        proponent_agent: Specific agent ID for proponent (empty = auto-select premium)
        opponent_agent: Specific agent ID for opponent (empty = auto-select premium)
        judge_agent: Specific agent ID for judge (empty = auto-select premium)
        max_rounds: Number of rounds (1 = single, 2+ = multi-round with rebuttals)
        config_path: Path to agents.yaml
    
    Returns:
        Formatted debate result with decision, reasoning, and synthesis report
    
    Example:
        ```python
        result = darwin_debate.invoke({
            "proposition": "We should adopt event-driven architecture",
            "context": "Team of 15, high throughput requirements",
            "max_rounds": 2
        })
        ```
    """
    from darwin.orchestrator.graph import build_darwin
    
    darwin = build_darwin(config_path)
    
    engine = create_debate_engine(
        proposition=proposition,
        proponent_agent=proponent_agent or None,
        opponent_agent=opponent_agent or None,
        judge_agent=judge_agent or None,
        max_rounds=max_rounds,
        orchestrator=darwin,
    )
    
    result = engine.debate(proposition, context)
    
    # Format as readable string
    output = []
    output.append(f"╔══════════════════════════════════════════════════════════╗")
    output.append(f"  DEBATE RESULT")
    output.append(f"╚══════════════════════════════════════════════════════════╝")
    output.append(f"")
    output.append(f"Proposição: {result.proposition}")
    output.append(f"")
    output.append(f"🏆 DECISÃO: {result.decision} (confiança: {result.confidence:.0%})")
    output.append(f"")
    output.append(f"📝 RAZÃO:")
    output.append(f"   {result.reasoning}")
    output.append(f"")
    
    if result.key_factors:
        output.append(f"🔑 FATORES DECISIVOS:")
        for f in result.key_factors:
            output.append(f"   • {f}")
        output.append(f"")
    
    if result.proponent_strengths:
        output.append(f"✅ PONTOS FORTES DO DEFENSOR:")
        for s in result.proponent_strengths:
            output.append(f"   • {s}")
        output.append(f"")
    
    if result.opponent_strengths:
        output.append(f"❌ PONTOS FORTES DO OPOSITOR:")
        for s in result.opponent_strengths:
            output.append(f"   • {s}")
        output.append(f"")
    
    if result.unresolved_issues:
        output.append(f"⚠️ QUESTÕES NÃO RESOLVIDAS:")
        for i in result.unresolved_issues:
            output.append(f"   • {i}")
        output.append(f"")
    
    if result.synthesis_proposal:
        output.append(f"🔄 PROPOSTA DE SÍNTESE:")
        output.append(f"   {result.synthesis_proposal}")
        output.append(f"")
    
    if result.conditions:
        output.append(f"📋 CONDIÇÕES PARA PROSSEGUIR:")
        for c in result.conditions:
            output.append(f"   • {c}")
        output.append(f"")
    
    output.append(f"💰 Custo total: ${result.total_cost_usd:.6f}")
    output.append(f"⏱️  Duração: {result.duration_seconds:.1f}s")
    output.append(f"")
    
    if result.synthesis_report:
        output.append(f"📄 RELATÓRIO DE SÍNTESE:")
        output.append(f"   {result.synthesis_report[:500]}...")
    
    return "\n".join(output)


class DarwinDebateTool(BaseTool):
    """BaseTool wrapper for the debate pattern."""
    
    name: str = "darwin_debate"
    description: str = (
        "Execute a structured debate: Proponent argues FOR, Opponent argues AGAINST, "
        "Judge decides. Use for critical decisions requiring thorough analysis. "
        "Returns decision, confidence, reasoning, and synthesis report."
    )
    
    args_schema: type = DebateInput
    
    # Configuration
    proponent_agent: str = ""
    opponent_agent: str = ""
    judge_agent: str = ""
    config_path: str = "config/agents.yaml"
    
    def _run(
        self,
        proposition: str,
        context: str = "",
        max_rounds: int = 2,
    ) -> str:
        return darwin_debate.invoke({
            "proposition": proposition,
            "context": context,
            "proponent_agent": self.proponent_agent,
            "opponent_agent": self.opponent_agent,
            "judge_agent": self.judge_agent,
            "max_rounds": max_rounds,
            "config_path": self.config_path,
        })
    
    async def _arun(
        self,
        proposition: str,
        context: str = "",
        max_rounds: int = 2,
    ) -> str:
        return self._run(proposition, context, max_rounds)


# ─── Factory Functions ───

def create_debate_runnable(
    proponent_agent: Optional[str] = None,
    opponent_agent: Optional[str] = None,
    judge_agent: Optional[str] = None,
    max_rounds: int = 2,
    config_path: str = "config/agents.yaml",
) -> DebateRunnable:
    """Create a DebateRunnable with specified agents."""
    return DebateRunnable(
        proponent_agent=proponent_agent,
        opponent_agent=opponent_agent,
        judge_agent=judge_agent,
        max_rounds=max_rounds,
        config_path=config_path,
    )


def create_debate_tool(
    proponent_agent: Optional[str] = None,
    opponent_agent: Optional[str] = None,
    judge_agent: Optional[str] = None,
    config_path: str = "config/agents.yaml",
) -> DarwinDebateTool:
    """Create a DarwinDebateTool with specified agents."""
    return DarwinDebateTool(
        proponent_agent=proponent_agent or "",
        opponent_agent=opponent_agent or "",
        judge_agent=judge_agent or "",
        config_path=config_path,
    )


# ─── LCEL Pipeline Helper ───

def create_debate_pipeline(
    config_path: str = "config/agents.yaml",
) -> Runnable:
    """
    Create a debate pipeline: input → debate → format output.
    
    Usage:
        pipeline = create_debate_pipeline()
        result = pipeline.invoke({"proposition": "Should we use GraphQL?"})
    """
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.runnables import RunnablePassthrough, RunnableLambda
    from darwin.langchain.models import create_darwin_model_by_tier
    
    debate_tool = create_debate_tool(config_path=config_path)
    
    # Format output nicely
    format_prompt = ChatPromptTemplate.from_template(
        "DEBATE RESULT FOR: {proposition}\n\n{debate_output}\n\n"
        "Provide a concise summary for stakeholders."
    )
    
    formatter = create_darwin_model_by_tier("summarize", tier="standard", config_path=config_path)
    
    return (
        RunnablePassthrough.assign(
            debate_output=RunnableLambda(
                lambda x: debate_tool.invoke({
                    "proposition": x["proposition"],
                    "context": x.get("context", ""),
                    "max_rounds": x.get("max_rounds", 2),
                })
            )
        )
        | format_prompt
        | formatter
        | RunnableLambda(lambda x: x.content)
    )