"""
Darwin Debate Pattern Module

Implements the Debate pattern: two models argue opposing positions,
a third judge model evaluates and decides.

Usage:
    from darwin.debate import DebateEngine, DebateConfig
    
    config = DebateConfig(
        proponent_agent="nvidia-llama4",
        opponent_agent="groq-gpt-oss-120b", 
        judge_agent="nvidia-deepseek",
        max_rounds=3,
    )
    engine = DebateEngine(config, darwin_orchestrator)
    
    result = engine.debate("Should we adopt microservices architecture?")
"""

from darwin.debate.engine import DebateEngine, DebateConfig, DebateResult, create_debate_engine, quick_debate
from darwin.debate.prompts import (
    DEBATE_PROPONENT_PROMPT,
    DEBATE_OPPONENT_PROMPT,
    DEBATE_JUDGE_PROMPT,
    DEBATE_SYNTHESIS_PROMPT,
)
from darwin.debate.langchain_integration import (
    DebateRunnable,
    DebateInput,
    DebateOutput,
    darwin_debate,
    DarwinDebateTool,
    create_debate_runnable,
    create_debate_tool,
    create_debate_pipeline,
)

__all__ = [
    "DebateEngine",
    "DebateConfig", 
    "DebateResult",
    "create_debate_engine",
    "quick_debate",
    "DEBATE_PROPONENT_PROMPT",
    "DEBATE_OPPONENT_PROMPT",
    "DEBATE_JUDGE_PROMPT",
    "DEBATE_SYNTHESIS_PROMPT",
    # LangChain integration
    "DebateRunnable",
    "DebateInput",
    "DebateOutput",
    "darwin_debate",
    "DarwinDebateTool",
    "create_debate_runnable",
    "create_debate_tool",
    "create_debate_pipeline",
]