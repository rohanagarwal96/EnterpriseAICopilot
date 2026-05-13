"""Integration test configuration."""
import pathlib

import pytest
from dotenv import load_dotenv

# Load .env from repo root so DATABASE_URL and other vars are available
_REPO_ROOT = pathlib.Path(__file__).parent.parent.parent
load_dotenv(_REPO_ROOT / ".env", override=False)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires Docker services running (run bash scripts/setup-local.sh first)",
    )
