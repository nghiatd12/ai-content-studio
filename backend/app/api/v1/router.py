from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import knowledge, production, projects, references, storyboard, system

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(references.router)
api_v1_router.include_router(knowledge.router)
api_v1_router.include_router(storyboard.router)
api_v1_router.include_router(production.router)
