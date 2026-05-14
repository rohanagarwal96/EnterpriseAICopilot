"""Shared FastAPI dependency shortcuts."""
from fastapi import Depends

from app.api.middleware.auth import get_current_user

# Use as a default value in route function signatures:
#   async def my_route(user: UserContext = CurrentUser): ...
CurrentUser = Depends(get_current_user)
