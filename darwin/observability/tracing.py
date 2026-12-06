"""
Darwin LangSmith Tracing

Provides comprehensive tracing for Darwin workflows with:
- Node-level tracing (briefing, planning, execution, validation, delivery)
- Agent call tracing with cost/token tracking
- Validation tracing
- Debate tracing
"""

from __future__ import annotations

import contextlib
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from functools import wraps

try:
    from langsmith import Client, traceable
    from langsmith.run_trees import RunTree
    LANGSMITH_AVAILABLE = True
except ImportError:
    LANGSMITH_AVAILABLE = False
    Client = None
    traceable = lambda *args, **kwargs: (lambda f: f)
    RunTree = None

from darwin.orchestrator.graph import DarwinOrchestrator
from darwin.debate.engine import DebateEngine, DebateResult


@dataclass
class TraceContext:
    """Context for a trace session."""
    run_id: str
    session_name: str
    project_name: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_time: float = field(default_factory=time.time)
    tags: List[str] = field(default_factory=list)


class DarwinTracer:
    """
    LangSmith tracer for Darwin workflows.
    
    Usage:
        tracer = DarwinTracer("my-darwin-project")
        
        # Trace orchestrator
        traced_orchestrator = tracer.trace_orchestrator(orchestrator)
        result = traced_orchestrator.run("task")
        
        # Trace debate
        traced_debate = tracer.trace_debate(engine)
        result = traced_debate.debate("proposition")
    """
    
    def __init__(
        self,
        project_name: str = "darwin",
        api_key: Optional[str] = None,
        auto_flush: bool = True,
    ):
        if not LANGSMITH_AVAILABLE:
            raise ImportError(
                "langsmith not installed. Install with: pip install langsmith"
            )
        
        self.project_name = project_name
        self.client = Client(api_key=api_key or os.environ.get("LANGCHAIN_API_KEY"))
        self.auto_flush = auto_flush
        self._current_trace: Optional[TraceContext] = None
        self._lock = threading.Lock()
        
        # Set environment for automatic tracing
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault("LANGCHAIN_PROJECT", project_name)
    
    @contextmanager
    def trace_session(
        self,
        session_name: str,
        metadata: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
    ):
        """Context manager for a trace session."""
        trace_ctx = TraceContext(
            run_id="",
            session_name=session_name,
            project_name=self.project_name,
            metadata=metadata or {},
            tags=tags or [],
        )
        
        with self._lock:
            self._current_trace = trace_ctx
        
        try:
            yield trace_ctx
        finally:
            with self._lock:
                self._current_trace = None
    
    def get_current_trace(self) -> Optional[TraceContext]:
        """Get current trace context."""
        with self._lock:
            return self._current_trace
    
    def trace_orchestrator(self, orchestrator: DarwinOrchestrator) -> "TracedOrchestrator":
        """Wrap orchestrator with tracing."""
        return TracedOrchestrator(orchestrator, self)
    
    def trace_debate(self, engine: DebateEngine) -> "TracedDebateEngine":
        """Wrap debate engine with tracing."""
        return TracedDebateEngine(engine, self)
    
    def create_run(
        self,
        name: str,
        run_type: str = "chain",
        inputs: Optional[Dict[str, Any]] = None,
        parent: Optional[RunTree] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RunTree:
        """Create a new LangSmith run."""
        if not LANGSMITH_AVAILABLE:
            return None
        
        run = RunTree(
            name=name,
            run_type=run_type,
            inputs=inputs or {},
            parent_run=parent,
            tags=tags or [],
            metadata=metadata or {},
            project_name=self.project_name,
        )
        return run
    
    def log_feedback(self, run_id: str, key: str, score: float, comment: str = ""):
        """Log feedback to LangSmith."""
        if not LANGSMITH_AVAILABLE:
            return
        self.client.create_feedback(
            run_id=run_id,
            key=key,
            score=score,
            comment=comment,
        )


class TracedOrchestrator:
    """Orchestrator wrapper with LangSmith tracing."""
    
    def __init__(self, orchestrator: DarwinOrchestrator, tracer: DarwinTracer):
        self.orchestrator = orchestrator
        self.tracer = tracer
        # Store original methods
        self._original_run = orchestrator.run
        self._original_briefing = orchestrator._briefing_node
        self._original_planning = orchestrator._planning_node
        self._original_execution = orchestrator._execution_node
        self._original_delivery = orchestrator._delivery_node
    
    def run(self, task: str) -> Dict[str, Any]:
        """Run with full tracing."""
        run = self.tracer.create_run(
            name="darwin_project",
            run_type="chain",
            inputs={"task": task},
            tags=["darwin", "orchestrator"],
            metadata={"task_length": len(task)},
        )
        
        if run:
            run.post()
        
        try:
            result = self._original_run(task)
            
            if run:
                run.end(
                    outputs={
                        "final_answer": result.get("final_answer", "")[:500],
                        "budget": result.get("budget_summary", {}),
                        "execution_log_count": len(result.get("execution_log", [])),
                    }
                )
                if self.tracer.auto_flush:
                    run.post()
            
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
                if self.tracer.auto_flush:
                    run.post()
            raise
    
    def _briefing_node(self, state):
        run = self.tracer.create_run(
            name="briefing",
            run_type="tool",
            inputs={"task": state.get("task", "")},
            tags=["darwin", "briefing"],
        )
        try:
            result = self._original_briefing(state)
            if run:
                run.end(outputs=result)
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
            raise
    
    def _planning_node(self, state):
        run = self.tracer.create_run(
            name="planning",
            run_type="chain",
            inputs={"task": state.get("task", "")},
            tags=["darwin", "planning"],
        )
        try:
            result = self._original_planning(state)
            if run:
                run.end(outputs={"plan_created": bool(result.get("plan"))})
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
            raise
    
    def _execution_node(self, state):
        run = self.tracer.create_run(
            name="execution",
            run_type="chain",
            inputs={"plan": state.get("plan", {})},
            tags=["darwin", "execution"],
        )
        try:
            result = self._original_execution(state)
            if run:
                exec_log = result.get("execution_log", [])
                run.end(outputs={
                    "subtasks_executed": len(exec_log),
                    "total_cost": sum(e.get("cost_usd", 0) for e in exec_log),
                })
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
            raise
    
    def _delivery_node(self, state):
        run = self.tracer.create_run(
            name="delivery",
            run_type="chain",
            inputs={"execution_log": state.get("execution_log", [])},
            tags=["darwin", "delivery"],
        )
        try:
            result = self._original_delivery(state)
            if run:
                run.end(outputs={
                    "final_answer_length": len(result.get("final_answer", "")),
                    "budget": result.get("budget_summary", {}),
                })
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
            raise


class TracedDebateEngine:
    """Debate engine wrapper with LangSmith tracing."""
    
    def __init__(self, engine: DebateEngine, tracer: DarwinTracer):
        self.engine = engine
        self.tracer = tracer
    
    def debate(self, proposition: str, context: str = "") -> "DebateResult":
        """Run debate with full tracing."""
        run = self.tracer.create_run(
            name="debate",
            run_type="chain",
            inputs={"proposition": proposition, "context": context},
            tags=["darwin", "debate"],
            metadata={
                "proponent": self.engine.proponent_spec.agent_id,
                "opponent": self.engine.opponent_spec.agent_id,
                "judge": self.engine.judge_spec.agent_id,
                "max_rounds": self.engine.config.max_rounds,
            },
        )
        
        if run:
            run.post()
        
        try:
            result = self.engine.debate(proposition, context)
            
            if run:
                run.end(
                    outputs={
                        "decision": result.decision,
                        "confidence": result.confidence,
                        "total_cost": result.total_cost_usd,
                        "duration": result.duration_seconds,
                        "rounds": len(result.rounds),
                    }
                )
                if self.tracer.auto_flush:
                    run.post()
            
            return result
        except Exception as e:
            if run:
                run.end(error=str(e))
                if self.tracer.auto_flush:
                    run.post()
            raise


# ─── Decorators for easy tracing ───

def trace_node(name: str, run_type: str = "tool", tags: Optional[List[str]] = None):
    """
    Decorator to trace a function as a LangSmith node.
    
    Usage:
        @trace_node("my_node", tags=["custom"])
        def my_function(x):
            return x * 2
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not LANGSMITH_AVAILABLE:
                return func(*args, **kwargs)
            
            tracer = get_tracer()
            run = tracer.create_run(
                name=name,
                run_type=run_type,
                inputs={"args": str(args)[:200], "kwargs": str(kwargs)[:200]},
                tags=["darwin", "node"] + (tags or []),
            )
            
            if run:
                run.post()
            
            try:
                result = func(*args, **kwargs)
                if run:
                    run.end(outputs={"result": str(result)[:500]})
                    if tracer.auto_flush:
                        run.post()
                return result
            except Exception as e:
                if run:
                    run.end(error=str(e))
                    if tracer.auto_flush:
                        run.post()
                raise
        return wrapper
    return decorator


def setup_langsmith(
    project_name: str = "darwin",
    api_key: Optional[str] = None,
    tracing: bool = True,
) -> Optional[DarwinTracer]:
    """
    Setup LangSmith tracing for Darwin.
    
    Usage:
        # In your code before running Darwin
        tracer = setup_langsmith("my-project", api_key="ls_...")
        
        # Or via environment variables
        # LANGCHAIN_TRACING_V2=true
        # LANGCHAIN_PROJECT=my-project
        # LANGCHAIN_API_KEY=ls_...
    """
    if not LANGSMITH_AVAILABLE:
        return None
    
    if tracing:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = project_name
    if api_key:
        os.environ["LANGCHAIN_API_KEY"] = api_key
    
    tracer = DarwinTracer(project_name, api_key)
    
    # Register as global
    import darwin.observability as obs
    obs._tracer = tracer
    
    return tracer


# ─── Global tracer getter ───

_global_tracer: Optional[DarwinTracer] = None


def get_tracer(project_name: str = "darwin") -> DarwinTracer:
    """Get or create global tracer."""
    global _global_tracer
    if _global_tracer is None:
        _global_tracer = DarwinTracer(project_name)
    return _global_tracer