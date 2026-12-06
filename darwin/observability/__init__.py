"""
Darwin Observability Module

Provides LangSmith tracing, metrics collection, and cost monitoring
for Darwin workflows.
"""

from darwin.observability.tracing import (
    DarwinTracer,
    trace_node,
    get_tracer,
    setup_langsmith,
)
from darwin.observability.metrics import (
    MetricsCollector,
    CostTracker,
    get_metrics_collector,
)
from darwin.observability.dashboard import (
    DashboardServer,
    create_dashboard_app,
)

__all__ = [
    "DarwinTracer",
    "trace_node",
    "get_tracer",
    "setup_langsmith",
    "MetricsCollector",
    "CostTracker",
    "get_metrics_collector",
    "DashboardServer",
    "create_dashboard_app",
]

# Global instances
_tracer = None
_metrics = None


def get_tracer(project_name: str = "darwin") -> "DarwinTracer":
    """Get or create global tracer."""
    global _tracer
    if _tracer is None:
        _tracer = DarwinTracer(project_name)
    return _tracer


def get_metrics_collector() -> "MetricsCollector":
    """Get or create global metrics collector."""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics