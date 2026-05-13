"""Tests for scripts/generate_dev_token.py.

All tests are skipped in SPEC-01. python-jose and python-dotenv are
installed in SPEC-02. Unskip these tests at the start of SPEC-02.
"""
import os
import subprocess
import sys

import pytest


SCRIPT = "scripts/generate_dev_token.py"
_VALID_SECRET = "a-test-secret-that-is-at-least-32-chars-long"


def _env_with(**overrides: str) -> dict[str, str]:
    """Return os.environ merged with overrides."""
    return {**os.environ, **overrides}


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
def test_exits_zero_with_valid_env() -> None:
    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=_env_with(
            JWT_SECRET=_VALID_SECRET,
            JWT_TEST_USER_ID="dev-user-001",
            JWT_TEST_USER_SCOPES="codebase:read,confluence:read,jira:read",
            JWT_ALGORITHM="HS256",
        ),
    )
    assert result.returncode == 0
    assert result.stdout.strip() != ""


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
def test_output_is_valid_jwt_with_correct_claims() -> None:
    from jose import jwt  # noqa: PLC0415  # type: ignore[import-untyped]

    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=_env_with(
            JWT_SECRET=_VALID_SECRET,
            JWT_TEST_USER_ID="dev-user-001",
            JWT_TEST_USER_SCOPES="codebase:read,confluence:read",
            JWT_ALGORITHM="HS256",
        ),
    )
    assert result.returncode == 0
    token = result.stdout.strip()
    payload = jwt.decode(token, _VALID_SECRET, algorithms=["HS256"])
    assert payload["sub"] == "dev-user-001"
    assert "codebase:read" in payload["scopes"]


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
def test_exits_nonzero_when_jwt_secret_missing() -> None:
    env = {k: v for k, v in os.environ.items() if k != "JWT_SECRET"}
    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode != 0
    assert "JWT_SECRET" in result.stderr
