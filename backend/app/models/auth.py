"""Authentication models."""
from pydantic import BaseModel


class UserContext(BaseModel):
    """Decoded JWT claims attached to every authenticated request."""

    user_id: str
    scopes: list[str]
    raw_token: str
