"""Prometheus counters (TRD §9): tool_calls_total, tool_errors_total, etc. NOT a tool."""
def setup_metrics(app) -> None:
    raise NotImplementedError("P2: mount /metrics")
