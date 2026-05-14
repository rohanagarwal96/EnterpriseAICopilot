"""Tool registry for the LangChain agent. Stub implementations replaced in SPEC-10-12."""
from langchain_core.tools import BaseTool, tool


def get_tools(user_token: str) -> list[BaseTool]:
    """Return the list of tools available to the agent for the given user."""

    @tool
    def search_codebase(query: str) -> str:
        """Search the paperless-ngx codebase for relevant code."""
        return f"[STUB — implemented in SPEC-10] query: {query}"

    @tool
    def search_confluence(query: str) -> str:
        """Search Confluence documentation for relevant pages."""
        return f"[STUB — implemented in SPEC-11] query: {query}"

    @tool
    def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        return f"[STUB — implemented in SPEC-12] query: {query}"

    return [search_codebase, search_confluence, search_jira]
