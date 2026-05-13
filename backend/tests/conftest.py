"""Backend test suite configuration."""
import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires real Azure OpenAI credentials in .env",
    )
