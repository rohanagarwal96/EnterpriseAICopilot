"""Root-level pytest configuration."""
import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires external services (Qdrant, Azure OpenAI)",
    )
