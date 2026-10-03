"""
API routers — one module per resource.

`rest_router` is mounted under `app.api_prefix`, `ws_router` under
`app.ws_prefix` (both from config.py).
"""

from fastapi import APIRouter

from app.api.routers import agent_ws, artifacts, documents, formatting, journals, latex, sessions, validation

rest_router = APIRouter()
for _module in (journals, documents, sessions, formatting, latex, validation, artifacts):
    rest_router.include_router(_module.router)

ws_router = agent_ws.router

__all__ = ["rest_router", "ws_router"]
