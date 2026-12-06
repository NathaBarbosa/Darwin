"""
Darwin Metrics Collection

Provides metrics collection, cost tracking, and performance monitoring
for Darwin workflows.
"""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import contextmanager


@dataclass
class AgentMetrics:
    """Metrics for a single agent."""
    agent_id: str
    provider: str
    tier: str
    total_calls: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    errors: int = 0
    last_used: Optional[str] = None
    capabilities_used: Dict[str, int] = field(default_factory=lambda: defaultdict(int))


@dataclass
class SessionMetrics:
    """Metrics for a session/run."""
    session_id: str
    start_time: float
    end_time: Optional[float] = None
    task: str = ""
    orchestrator_type: str = "project"  # "project", "chat", "debate"
    total_calls: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    agents_used: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    phases: Dict[str, Dict] = field(default_factory=dict)
    success: bool = True
    error: Optional[str] = None


@dataclass
class CostBreakdown:
    """Detailed cost breakdown."""
    by_agent: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    by_provider: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    by_tier: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    by_capability: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    by_phase: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    total: float = 0.0


class MetricsCollector:
    """
    Central metrics collector for Darwin.
    
    Tracks:
    - Per-agent metrics (calls, tokens, cost, latency)
    - Per-session metrics
    - Cost breakdowns
    - Performance metrics
    """
    
    def __init__(self, storage_path: str = "logs/metrics"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self._agent_metrics: Dict[str, AgentMetrics] = {}
        self._session_metrics: List[SessionMetrics] = []
        self._current_session: Optional[SessionMetrics] = None
        self._lock = threading.Lock()
        
        # Load existing metrics
        self._load_metrics()
    
    def _load_metrics(self):
        """Load metrics from disk."""
        metrics_file = self.storage_path / "metrics.json"
        if metrics_file.exists():
            try:
                data = json.loads(metrics_file.read_text())
                # Restore agent metrics
                for agent_id, m in data.get("agents", {}).items():
                    self._agent_metrics[agent_id] = AgentMetrics(**m)
                # Restore recent sessions (last 100)
                for s in data.get("sessions", [])[-100:]:
                    self._session_metrics.append(SessionMetrics(**s))
            except Exception:
                pass  # Ignore corrupt files
    
    def _save_metrics(self):
        """Save metrics to disk."""
        metrics_file = self.storage_path / "metrics.json"
        data = {
            "agents": {k: v.__dict__ for k, v in self._agent_metrics.items()},
            "sessions": [s.__dict__ for s in self._session_metrics[-100:]],
            "updated_at": datetime.now().isoformat(),
        }
        metrics_file.write_text(json.dumps(data, indent=2))
    
    def record_agent_call(
        self,
        agent_id: str,
        provider: str,
        tier: str,
        capability: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        latency_ms: float,
        error: bool = False,
    ):
        """Record an agent call."""
        with self._lock:
            if agent_id not in self._agent_metrics:
                # Need to get spec from registry - for now use provided info
                self._agent_metrics[agent_id] = AgentMetrics(
                    agent_id=agent_id,
                    provider=provider,
                    tier=tier,
                )
            
            m = self._agent_metrics[agent_id]
            m.total_calls += 1
            m.total_input_tokens += input_tokens
            m.total_output_tokens += output_tokens
            m.total_cost_usd += cost_usd
            m.total_latency_ms += latency_ms
            m.capabilities_used[capability] += 1
            m.last_used = datetime.now().isoformat()
            if error:
                m.errors += 1
            
            # Update session if active
            if self._current_session:
                self._current_session.total_calls += 1
                self._current_session.total_tokens += input_tokens + output_tokens
                self._current_session.total_cost_usd += cost_usd
                self._current_session.total_latency_ms += latency_ms
                self._current_session.agents_used[agent_id] += 1
    
    def start_session(
        self,
        session_id: str,
        task: str,
        orchestrator_type: str = "project",
    ) -> SessionMetrics:
        """Start a new metrics session."""
        with self._lock:
            session = SessionMetrics(
                session_id=session_id,
                start_time=time.time(),
                task=task,
                orchestrator_type=orchestrator_type,
            )
            self._current_session = session
            return session
    
    def end_session(
        self,
        session_id: str,
        success: bool = True,
        error: Optional[str] = None,
    ) -> Optional[SessionMetrics]:
        """End a metrics session."""
        with self._lock:
            session = next(
                (s for s in self._session_metrics if s.session_id == session_id),
                None
            )
            if not session and self._current_session:
                session = self._current_session
            
            if session:
                session.end_time = time.time()
                session.success = success
                session.error = error
                self._session_metrics.append(session)
                self._current_session = None
                self._save_metrics()
                return session
            return None
    
    def record_phase(
        self,
        session_id: str,
        phase: str,
        duration_ms: float,
        calls: int = 0,
        cost_usd: float = 0.0,
        metadata: Optional[Dict] = None,
    ):
        """Record a phase within a session."""
        with self._lock:
            session = next(
                (s for s in self._session_metrics if s.session_id == session_id),
                None
            )
            if not session and self._current_session:
                session = self._current_session
            
            if session:
                session.phases[phase] = {
                    "duration_ms": duration_ms,
                    "calls": calls,
                    "cost_usd": cost_usd,
                    "metadata": metadata or {},
                }
    
    def get_agent_metrics(self, agent_id: str) -> Optional[AgentMetrics]:
        """Get metrics for a specific agent."""
        with self._lock:
            return self._agent_metrics.get(agent_id)
    
    def get_all_agent_metrics(self) -> Dict[str, AgentMetrics]:
        """Get all agent metrics."""
        with self._lock:
            return dict(self._agent_metrics)
    
    def get_cost_breakdown(self) -> CostBreakdown:
        """Get cost breakdown across all dimensions."""
        with self._lock:
            breakdown = CostBreakdown()
            for m in self._agent_metrics.values():
                breakdown.by_agent[m.agent_id] += m.total_cost_usd
                breakdown.by_provider[m.provider] += m.total_cost_usd
                breakdown.by_tier[m.tier] += m.total_cost_usd
                for cap, count in m.capabilities_used.items():
                    # Approximate cost per capability
                    if m.total_calls > 0:
                        cost_per_call = m.total_cost_usd / m.total_calls
                        breakdown.by_capability[cap] += cost_per_call * count
                breakdown.total += m.total_cost_usd
            return breakdown
    
    def get_session_metrics(self, session_id: str) -> Optional[SessionMetrics]:
        """Get metrics for a specific session."""
        with self._lock:
            return next(
                (s for s in self._session_metrics if s.session_id == session_id),
                None
            )
    
    def get_recent_sessions(self, limit: int = 10) -> List[SessionMetrics]:
        """Get recent sessions."""
        with self._lock:
            return self._session_metrics[-limit:]
    
    def get_summary(self) -> Dict[str, Any]:
        """Get overall metrics summary."""
        with self._lock:
            total_calls = sum(m.total_calls for m in self._agent_metrics.values())
            total_tokens = sum(m.total_input_tokens + m.total_output_tokens 
                             for m in self._agent_metrics.values())
            total_cost = sum(m.total_cost_usd for m in self._agent_metrics.values())
            total_latency = sum(m.total_latency_ms for m in self._agent_metrics.values())
            
            return {
                "total_agents": len(self._agent_metrics),
                "total_calls": total_calls,
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost,
                "avg_latency_ms": total_latency / total_calls if total_calls > 0 else 0,
                "total_sessions": len(self._session_metrics),
                "successful_sessions": sum(1 for s in self._session_metrics if s.success),
                "cost_breakdown": self.get_cost_breakdown().__dict__,
            }
    
    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format."""
        lines = [
            "# HELP darwin_total_calls Total number of agent calls",
            "# TYPE darwin_total_calls counter",
            f'darwin_total_calls {sum(m.total_calls for m in self._agent_metrics.values())}',
            "# HELP darwin_total_cost_usd Total cost in USD",
            "# TYPE darwin_total_cost_usd gauge",
            f'darwin_total_cost_usd {sum(m.total_cost_usd for m in self._agent_metrics.values())}',
            "# HELP darwin_total_tokens Total tokens used",
            "# TYPE darwin_total_tokens counter",
            f'darwin_total_tokens {sum(m.total_input_tokens + m.total_output_tokens for m in self._agent_metrics.values())}',
        ]
        
        # Per-agent metrics
        for m in self._agent_metrics.values():
            safe_id = m.agent_id.replace("-", "_").replace(".", "_")
            lines.extend([
                f'# HELP darwin_agent_calls Total calls for {m.agent_id}',
                f'# TYPE darwin_agent_calls counter',
                f'darwin_agent_calls{{agent="{m.agent_id}",provider="{m.provider}",tier="{m.tier}"}} {m.total_calls}',
                f'# HELP darwin_agent_cost_usd Cost for {m.agent_id}',
                f'# TYPE darwin_agent_cost_usd gauge',
                f'darwin_agent_cost_usd{{agent="{m.agent_id}"}} {m.total_cost_usd}',
            ])
        
        return "\n".join(lines)


class CostTracker:
    """
    Real-time cost tracker with alerts.
    
    Integrates with TokenBudgetManager to provide real-time
    cost tracking and alerting.
    """
    
    def __init__(
        self,
        budget_manager: Any,  # TokenBudgetManager
        metrics_collector: Optional[MetricsCollector] = None,
        alert_thresholds: Optional[Dict[str, float]] = None,
    ):
        self.budget = budget_manager
        self.metrics = metrics_collector or MetricsCollector()
        self.alert_thresholds = alert_thresholds or {
            "warning_percent": 80,
            "critical_percent": 95,
        }
        self._alerts_fired: set = set()
        self._lock = threading.Lock()
    
    def record_call(
        self,
        agent_id: str,
        provider: str,
        tier: str,
        capability: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        latency_ms: float,
    ):
        """Record a call and check budget."""
        # Record in metrics
        self.metrics.record_agent_call(
            agent_id, provider, tier, capability,
            input_tokens, output_tokens, cost_usd, latency_ms
        )
        
        # Check budget and fire alerts
        self._check_budget_alerts()
    
    def _check_budget_alerts(self):
        """Check budget and fire alerts if thresholds crossed."""
        summary = self.budget.summary()
        spent = summary.get("spent_usd", 0)
        limit = summary.get("daily_limit_usd", 1)
        percent = (spent / limit * 100) if limit > 0 else 0
        
        with self._lock:
            # Warning threshold
            if percent >= self.alert_thresholds["warning_percent"]:
                if "warning" not in self._alerts_fired:
                    self._fire_alert("warning", f"Budget at {percent:.1f}% (${spent:.4f}/${limit:.4f})")
                    self._alerts_fired.add("warning")
            
            # Critical threshold
            if percent >= self.alert_thresholds["critical_percent"]:
                if "critical" not in self._alerts_fired:
                    self._fire_alert("critical", f"Budget CRITICAL at {percent:.1f}% (${spent:.4f}/${limit:.4f})")
                    self._alerts_fired.add("critical")
    
    def _fire_alert(self, level: str, message: str):
        """Fire an alert (can be extended for webhooks, email, etc.)."""
        print(f"[{level.upper()}] Budget Alert: {message}")
        # TODO: Add webhook/email/Slack integration
    
    def get_budget_status(self) -> Dict[str, Any]:
        """Get current budget status with alerts."""
        summary = self.budget.summary()
        spent = summary.get("spent_usd", 0)
        limit = summary.get("daily_limit_usd", 1)
        percent = (spent / limit * 100) if limit > 0 else 0
        
        return {
            **summary,
            "percent_used": percent,
            "alerts_fired": list(self._alerts_fired),
            "status": "critical" if percent >= 95 else "warning" if percent >= 80 else "ok",
        }


# ─── Global metrics collector ───

_global_metrics: Optional[MetricsCollector] = None


def get_metrics_collector(storage_path: str = "logs/metrics") -> MetricsCollector:
    """Get or create global metrics collector."""
    global _global_metrics
    if _global_metrics is None:
        _global_metrics = MetricsCollector(storage_path)
    return _global_metrics