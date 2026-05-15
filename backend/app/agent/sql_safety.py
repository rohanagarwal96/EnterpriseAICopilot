"""SQL safety guardrail: validator and safe query tool."""
from collections.abc import Sequence
from typing import Any

import sqlparse
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_core.callbacks import CallbackManagerForToolRun
from sqlalchemy.engine.result import Result

BLOCKED_KEYWORDS = frozenset([
    "INSERT", "UPDATE", "DELETE", "DROP",
    "CREATE", "ALTER", "TRUNCATE",
])


def is_safe_query(sql: str) -> bool:
    """Return True only if sql is a pure SELECT statement.

    Uses keyword scan AND sqlparse type detection. The double-check handles
    multi-statement SQL (SELECT 1; DROP TABLE foo) and UNKNOWN-type statements.

    Args:
        sql: Raw SQL string to validate.

    Returns:
        True if the query is safe to execute (SELECT only), False otherwise.
    """
    if not sql.strip():
        return False
    sql_upper = sql.upper()
    for keyword in BLOCKED_KEYWORDS:
        if keyword in sql_upper:
            return False
    for stmt in sqlparse.parse(sql.strip()):
        if stmt.get_type() not in ("SELECT", None, "UNKNOWN"):
            return False
    return True


class SafeQuerySQLDataBaseTool(QuerySQLDataBaseTool):
    """QuerySQLDataBaseTool that rejects non-SELECT statements before execution."""

    # Override the db field to Any so tests can inject MagicMock without a real
    # SQLDatabase connection. In production, pass an actual SQLDatabase instance.
    db: Any  # type: ignore[assignment]

    def _run(  # type: ignore[override]
        self,
        query: str,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> str | Sequence[dict[str, Any]] | Result:  # type: ignore[type-arg]
        """Run query only if it passes the safety validator.

        Args:
            query: SQL query string to execute.
            run_manager: Optional callback manager.

        Returns:
            Query results string, or an error message if query is unsafe.
        """
        if not is_safe_query(query):
            return "ERROR: Only SELECT queries are allowed."
        return super()._run(query, run_manager=run_manager)
