"""SQL toolkit builder for the NL query agent."""
import structlog
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_community.utilities import SQLDatabase
from langchain_core.tools import BaseTool

from app.agent.sql_safety import SafeQuerySQLDataBaseTool
from app.config import get_settings
from app.llm import get_llm

logger = structlog.get_logger()

PAPERLESS_TABLES = [
    "documents_document",
    "documents_tag",
    "documents_document_tags",
    "documents_correspondent",
    "documents_documenttype",
]


def get_sql_tools() -> list[BaseTool]:
    """Return SQL toolkit tools with SafeQuerySQLDataBaseTool substituted in.

    Connects to the Postgres database defined by DATABASE_URL in settings.
    Only call this when mode='query' — it creates a SQLAlchemy connection.
    Falls back to all available tables if the paperless-ngx tables are absent
    (e.g. local dev environment without imported data).

    Returns:
        List of LangChain tools: safe query executor, schema info,
        table lister, and SQL query checker.
    """
    settings = get_settings()
    try:
        db = SQLDatabase.from_uri(
            settings.database_url,
            include_tables=PAPERLESS_TABLES,
            sample_rows_in_table_info=2,
        )
    except ValueError:
        logger.warning("sql_tools_paperless_tables_missing", tables=PAPERLESS_TABLES,
                       msg="Falling back to all available tables")
        db = SQLDatabase.from_uri(
            settings.database_url,
            sample_rows_in_table_info=2,
        )
    toolkit = SQLDatabaseToolkit(db=db, llm=get_llm())
    return [
        SafeQuerySQLDataBaseTool(db=db)
        if isinstance(t, QuerySQLDataBaseTool)
        else t
        for t in toolkit.get_tools()
    ]
