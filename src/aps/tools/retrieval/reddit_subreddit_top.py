"""reddit_subreddit_top — retrieval tool stub. P2: implement like tools/retrieval/github_issues.py.
Done = typed args, real source call, fixture fallback, unit test (EVALUATION §6)."""
from pydantic import BaseModel
from aps.tools.base import BaseTool
from aps.state.models import ToolResult


class Args(BaseModel):
    query: str = ""


class _Tool(BaseTool):
    name = "reddit_subreddit_top"
    namespace = "retrieval"
    description = "TODO(P2): describe so the model picks this for the right job."
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        raise NotImplementedError("P2: implement reddit_subreddit_top")


TOOL = _Tool()
