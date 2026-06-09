"""detect_trend_signal — analysis tool stub (operates on retrieved data, no live source)."""
from pydantic import BaseModel
from aps.tools.base import BaseTool
from aps.state.models import ToolResult


class Args(BaseModel):
    pass


class _Tool(BaseTool):
    name = "detect_trend_signal"
    namespace = "analysis"
    description = "TODO(P2): describe the operation this performs on retrieved data."
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        raise NotImplementedError("P2: implement detect_trend_signal")


TOOL = _Tool()
