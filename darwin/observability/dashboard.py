"""
Darwin Observability Dashboard

Provides a web-based dashboard for monitoring Darwin metrics,
costs, and performance in real-time.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from flask import Flask, jsonify, render_template_string, request
    from flask_socketio import SocketIO, emit
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False
    Flask = None
    SocketIO = None

from darwin.observability.metrics import (
    MetricsCollector,
    CostTracker,
    get_metrics_collector,
)

# ─── HTML Template ───

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Darwin Observatory</title>
    <script src="https://cdn.socket.io/4.7.2/socket.io.min.js"></script>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #0d1117;
            --bg-secondary: #161b22;
            --border: #30363d;
            --text: #e6edf3;
            --text-muted: #8b949e;
            --accent: #58a6ff;
            --accent-green: #3fb950;
            --accent-red: #f85149;
            --accent-yellow: #d29922;
        }
        * { font-family: 'JetBrains Mono', monospace; }
        body { background: var(--bg); color: var(--text); margin: 0; min-height: 100vh; }
        .card { background: var(--bg-secondary); border: 1px solid var(--border); border-radius: 8px; padding: 1.5rem; }
        .metric { display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid var(--border); }
        .metric:last-child { border-bottom: none; }
        .metric-label { color: var(--text-muted); }
        .metric-value { font-weight: 600; }
        .status-ok { color: var(--accent-green); }
        .status-warning { color: var(--accent-yellow); }
        .status-critical { color: var(--accent-red); }
        .agent-row { display: grid; grid-template-columns: 2fr 1fr 1fr 1fr 1fr; gap: 1rem; padding: 0.75rem; border-bottom: 1px solid var(--border); }
        .agent-header { font-weight: 600; color: var(--text-muted); text-transform: uppercase; font-size: 0.75rem; letter-spacing: 0.05em; }
        .chart-container { height: 300px; position: relative; }
        .live-badge { display: inline-flex; align-items: center; gap: 0.25rem; color: var(--accent-green); font-size: 0.75rem; }
        .live-badge::before { content: ''; width: 8px; height: 8px; background: var(--accent-green); border-radius: 50%; animation: pulse 1.5s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
        .phase-bar { height: 8px; background: var(--border); border-radius: 4px; overflow: hidden; }
        .phase-fill { height: 100%; background: var(--accent); transition: width 0.3s ease; }
    </style>
</head>
<body class="font-mono">
    <header class="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <h1 class="text-xl font-bold">Darwin Observatory</h1>
        <div class="flex items-center gap-4">
            <span class="live-badge">LIVE</span>
            <span class="text-sm text-gray-400" id="lastUpdate">Last update: --</span>
        </div>
    </header>
    
    <main class="p-6 space-y-6 max-w-7xl mx-auto">
        <!-- Overview Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
            <div class="card">
                <div class="metric-label">Total Calls</div>
                <div class="metric-value text-3xl" id="totalCalls">--</div>
            </div>
            <div class="card">
                <div class="metric-label">Total Cost</div>
                <div class="metric-value text-3xl text-green-400" id="totalCost">$0.0000</div>
            </div>
            <div class="card">
                <div class="metric-label">Total Tokens</div>
                <div class="metric-value text-3xl" id="totalTokens">--</div>
            </div>
            <div class="card">
                <div class="metric-label">Avg Latency</div>
                <div class="metric-value text-3xl" id="avgLatency">--ms</div>
            </div>
            <div class="card">
                <div class="metric-label">Sessions</div>
                <div class="metric-value text-3xl" id="totalSessions">--</div>
            </div>
        </div>
        
        <!-- Budget & Cost Breakdown -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div class="card">
                <h3 class="text-lg font-semibold mb-4">Budget Status</h3>
                <div class="space-y-3" id="budgetStatus">
                    <div class="metric">
                        <span class="metric-label">Daily Limit</span>
                        <span class="metric-value" id="budgetLimit">$0.00</span>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Spent</span>
                        <span class="metric-value" id="budgetSpent">$0.00</span>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Remaining</span>
                        <span class="metric-value" id="budgetRemaining">$0.00</span>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Usage</span>
                        <div class="w-full">
                            <div class="phase-bar">
                                <div class="phase-fill" id="budgetBar" style="width: 0%"></div>
                            </div>
                            <span class="text-sm text-gray-400" id="budgetPercent">0%</span>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3 class="text-lg font-semibold mb-4">Cost by Provider</h3>
                <canvas id="providerChart" class="chart-container"></canvas>
            </div>
            
            <div class="card lg:col-span-2">
                <h3 class="text-lg font-semibold mb-4">Cost by Tier</h3>
                <canvas id="tierChart" class="chart-container"></canvas>
            </div>
        </div>
        
        <!-- Agents Table -->
        <div class="card">
            <h3 class="text-lg font-semibold mb-4">Agent Performance</h3>
            <div class="overflow-x-auto">
                <table class="w-full">
                    <thead>
                        <tr class="agent-header">
                            <th class="text-left">Agent</th>
                            <th>Calls</th>
                            <th>Tokens</th>
                            <th>Cost</th>
                            <th>Avg Latency</th>
                        </tr>
                    </thead>
                    <tbody id="agentsTable">
                        <tr><td colspan="5" class="py-8 text-center text-gray-400">Loading...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>
        
        <!-- Recent Sessions -->
        <div class="card">
            <h3 class="text-lg font-semibold mb-4">Recent Sessions</h3>
            <div class="space-y-2" id="sessionsList">
                <div class="text-center text-gray-400 py-8">Loading...</div>
            </div>
        </div>
    </main>
    
    <script>
        // Initialize Socket.IO
        const socket = io();
        
        // Chart instances
        let providerChart = null;
        let tierChart = null;
        
        // Initialize charts
        function initCharts() {
            const ctx1 = document.getElementById('providerChart').getContext('2d');
            providerChart = new Chart(ctx1, {
                type: 'doughnut',
                data: { labels: [], datasets: [{ data: [], backgroundColor: ['#58a6ff', '#3fb950', '#f85149', '#d29922', '#a371f7', '#39c5cf'] }] },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: { color: '#8b949e', font: { family: 'JetBrains Mono' } } } } }
            });
            
            const ctx2 = document.getElementById('tierChart').getContext('2d');
            tierChart = new Chart(ctx2, {
                type: 'bar',
                data: { labels: ['economy', 'standard', 'premium'], datasets: [{ label: 'Cost (USD)', data: [0,0,0], backgroundColor: ['#3fb950', '#58a6ff', '#f85149'] }] },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { color: '#8b949e' } }, x: { ticks: { color: '#8b949e' } } } }
            });
        }
        
        // Update dashboard with data
        function updateDashboard(data) {
            // Update overview cards
            document.getElementById('totalCalls').textContent = data.summary.total_calls.toLocaleString();
            document.getElementById('totalCost').textContent = '$' + data.summary.total_cost_usd.toFixed(4);
            document.getElementById('totalTokens').textContent = data.summary.total_tokens.toLocaleString();
            document.getElementById('avgLatency').textContent = data.summary.avg_latency_ms.toFixed(1) + 'ms';
            document.getElementById('totalSessions').textContent = data.summary.total_sessions;
            
            // Budget
            const budget = data.budget;
            document.getElementById('budgetLimit').textContent = '$' + budget.daily_limit_usd.toFixed(2);
            document.getElementById('budgetSpent').textContent = '$' + budget.spent_usd.toFixed(4);
            document.getElementById('budgetRemaining').textContent = '$' + budget.remaining_usd.toFixed(4);
            const pct = budget.percent_used || 0;
            document.getElementById('budgetPercent').textContent = pct.toFixed(1) + '%';
            document.getElementById('budgetBar').style.width = pct + '%';
            document.getElementById('budgetBar').style.backgroundColor = 
                pct >= 95 ? '#f85149' : pct >= 80 ? '#d29922' : '#3fb950';
            document.getElementById('budgetBar').className = 'phase-fill';
            
            // Provider chart
            if (providerChart && data.cost_breakdown.by_provider) {
                providerChart.data.labels = Object.keys(data.cost_breakdown.by_provider);
                providerChart.data.datasets[0].data = Object.values(data.cost_breakdown.by_provider);
                providerChart.update();
            }
            
            // Tier chart
            if (tierChart && data.cost_breakdown.by_tier) {
                tierChart.data.datasets[0].data = [
                    data.cost_breakdown.by_tier.economy || 0,
                    data.cost_breakdown.by_tier.standard || 0,
                    data.cost_breakdown.by_tier.premium || 0
                ];
                tierChart.update();
            }
            
            // Agents table
            const agentsTbody = document.getElementById('agentsTable');
            if (data.agents) {
                agentsTbody.innerHTML = Object.entries(data.agents).map(([id, m]) => `
                    <tr class="border-t border-gray-800">
                        <td class="py-3 px-2 font-medium">${id}</td>
                        <td class="py-3 px-2 text-gray-300">${m.total_calls.toLocaleString()}</td>
                        <td class="py-3 px-2 text-gray-300">${(m.total_input_tokens + m.total_output_tokens).toLocaleString()}</td>
                        <td class="py-3 px-2 text-green-400 font-medium">$${m.total_cost_usd.toFixed(6)}</td>
                        <td class="py-3 px-2 text-gray-300">${m.total_calls > 0 ? (m.total_latency_ms / m.total_calls).toFixed(1) : 0}ms</td>
                    </tr>
                `).join('');
            }
            
            // Sessions
            const sessionsDiv = document.getElementById('sessionsList');
            if (data.recent_sessions) {
                sessionsDiv.innerHTML = data.recent_sessions.map(s => `
                    <div class="flex items-center justify-between p-3 border-b border-gray-800">
                        <div>
                            <span class="font-medium">${s.task.substring(0, 60)}...</span>
                            <span class="text-xs text-gray-400 ml-2">${s.orchestrator_type}</span>
                        </div>
                        <div class="flex items-center gap-4 text-sm">
                            <span class="${s.success ? 'text-green-400' : 'text-red-400'}">
                                ${s.success ? '✓' : '✗'}
                            </span>
                            <span class="text-gray-400">$${s.total_cost_usd.toFixed(4)}</span>
                            <span class="text-gray-400">${s.total_calls} calls</span>
                            <span class="text-gray-400">${new Date(s.start_time * 1000).toLocaleTimeString()}</span>
                        </div>
                    </div>
                `).join('');
            }
            
            document.getElementById('lastUpdate').textContent = 'Last update: ' + new Date().toLocaleTimeString();
        }
        
        // Socket events
        socket.on('connect', () => {
            console.log('Connected to Darwin Observatory');
        });
        
        socket.on('metrics_update', (data) => {
            updateDashboard(data);
        });
        
        socket.on('disconnect', () => {
            console.log('Disconnected from Darwin Observatory');
        });
        
        // Initialize on load
        document.addEventListener('DOMContentLoaded', () => {
            initCharts();
            // Request initial data
            fetch('/api/metrics').then(r => r.json()).then(updateDashboard);
        });
    </script>
</body>
</html>
"""


class DashboardServer:
    """
    Web-based dashboard for Darwin observability.
    
    Provides real-time metrics, cost tracking, and performance monitoring
    via a web interface with WebSocket updates.
    
    Usage:
        server = DashboardServer(metrics_collector, cost_tracker)
        server.run(host="0.0.0.0", port=8080)
    """
    
    def __init__(
        self,
        metrics_collector: Optional[MetricsCollector] = None,
        cost_tracker: Optional[CostTracker] = None,
        host: str = "0.0.0.0",
        port: int = 8080,
        debug: bool = False,
    ):
        if not FLASK_AVAILABLE:
            raise ImportError(
                "Flask not installed. Install with: pip install flask flask-socketio"
            )
        
        self.metrics = metrics_collector or get_metrics_collector()
        self.cost_tracker = cost_tracker
        self.host = host
        self.port = port
        self.debug = debug
        
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'darwin-observatory-secret'
        self.socketio = SocketIO(self.app, cors_allowed_origins="*")
        
        self._setup_routes()
        self._setup_socketio()
        self._running = False
    
    def _setup_routes(self):
        """Setup Flask routes."""
        
        @self.app.route("/")
        def index():
            return render_template_string(DASHBOARD_HTML)
        
        @self.app.route("/api/metrics")
        def api_metrics():
            return jsonify(self._get_metrics_data())
        
        @self.app.route("/api/budget")
        def api_budget():
            if self.cost_tracker:
                return jsonify(self.cost_tracker.get_budget_status())
            return jsonify({})
        
        @self.app.route("/api/agents")
        def api_agents():
            agents = self.metrics.get_all_agent_metrics()
            return jsonify({k: asdict(v) for k, v in agents.items()})
        
        @self.app.route("/api/sessions")
        def api_sessions():
            sessions = self.metrics.get_recent_sessions(20)
            return jsonify([asdict(s) for s in sessions])
        
        @self.app.route("/api/prometheus")
        def api_prometheus():
            return self.metrics.export_prometheus(), 200, {'Content-Type': 'text/plain'}
        
        @self.app.route("/health")
        def health():
            return jsonify({"status": "ok", "timestamp": time.time()})
    
    def _setup_socketio(self):
        """Setup SocketIO events for real-time updates."""
        
        @self.socketio.on("connect")
        def handle_connect():
            emit("metrics_update", self._get_metrics_data())
        
        @self.socketio.on("request_update")
        def handle_update_request():
            emit("metrics_update", self._get_metrics_data())
    
    def _get_metrics_data(self) -> Dict[str, Any]:
        """Get formatted metrics data for dashboard."""
        summary = self.metrics.get_summary()
        agents = self.metrics.get_all_agent_metrics()
        recent_sessions = self.metrics.get_recent_sessions(10)
        cost_breakdown = self.metrics.get_cost_breakdown()
        budget = self.cost_tracker.get_budget_status() if self.cost_tracker else {}
        
        return {
            "summary": summary,
            "agents": {k: asdict(v) for k, v in agents.items()},
            "recent_sessions": [asdict(s) for s in recent_sessions],
            "cost_breakdown": cost_breakdown.__dict__,
            "budget": budget,
            "timestamp": time.time(),
        }
    
    def start_background_updates(self, interval: float = 5.0):
        """Start background thread to push updates via WebSocket."""
        def push_updates():
            while self._running:
                time.sleep(interval)
                if self._running:
                    self.socketio.emit("metrics_update", self._get_metrics_data())
        
        self._running = True
        thread = threading.Thread(target=push_updates, daemon=True)
        thread.start()
        return thread
    
    def run(self, **kwargs):
        """Run the dashboard server."""
        self.start_background_updates()
        self.socketio.run(self.app, host=self.host, port=self.port, debug=self.debug, **kwargs)
    
    def stop(self):
        """Stop the dashboard server."""
        self._running = False


def create_dashboard_app(
    metrics_collector: Optional[MetricsCollector] = None,
    cost_tracker: Optional[CostTracker] = None,
) -> Flask:
    """
    Create a Flask app for the dashboard (without running).
    
    Usage:
        app = create_dashboard_app(metrics, cost_tracker)
        # Mount in existing Flask app or run with gunicorn
    """
    server = DashboardServer(metrics_collector, cost_tracker)
    return server.app


# ─── CLI Entry Point ───

def run_dashboard_cli(
    host: str = "0.0.0.0",
    port: int = 8080,
    config_path: str = "config/agents.yaml",
    debug: bool = False,
):
    """Run dashboard as CLI command."""
    from darwin.orchestrator.graph import build_darwin
    from darwin.budget.manager import TokenBudgetManager
    
    darwin = build_darwin(config_path)
    metrics = get_metrics_collector()
    cost_tracker = CostTracker(darwin.budget, metrics)
    
    server = DashboardServer(metrics, cost_tracker, host, port, debug)
    console = __import__('rich').console.Console()
    console.print(f"[bold cyan]Starting Darwin Observatory on http://{host}:{port}[/bold cyan]")
    console.print("[dim]Press Ctrl+C to stop[/dim]")
    
    try:
        server.run()
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down...[/yellow]")
        server.stop()