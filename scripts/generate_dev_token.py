#!/usr/bin/env python3
# Requires: pip install python-jose python-dotenv  (installed in SPEC-02)
"""Generate a dev JWT for local authentication testing."""
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
from jose import jwt

load_dotenv()

secret = os.getenv("JWT_SECRET")
if not secret:
    print("ERROR: JWT_SECRET not set in .env", file=sys.stderr)
    sys.exit(1)

payload = {
    "sub": os.getenv("JWT_TEST_USER_ID", "dev-user-001"),
    "scopes": os.getenv(
        "JWT_TEST_USER_SCOPES", "codebase:read,confluence:read,jira:read"
    ).split(","),
    "iat": int(datetime.now(tz=timezone.utc).timestamp()),
    "exp": 9999999999,  # far future — local dev only
}

token = jwt.encode(payload, secret, algorithm=os.getenv("JWT_ALGORITHM", "HS256"))
print(token)
