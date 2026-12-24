from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import creative_assets, explainer_2d, filmmaking, knowledge, production, projects, references, storyboard, system, visual_diversity, voice_studio

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(references.router)
api_v1_router.include_router(knowledge.router)
api_v1_router.include_router(storyboard.router)
api_v1_router.include_router(production.router)
api_v1_router.include_router(filmmaking.router)
api_v1_router.include_router(visual_diversity.router)
api_v1_router.include_router(explainer_2d.router)
api_v1_router.include_router(creative_assets.router)
api_v1_router.include_router(voice_studio.router)
