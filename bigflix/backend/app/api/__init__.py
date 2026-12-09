from fastapi import APIRouter
from . import auth, movies, events, recommendations, ops, ops_stream, library, billing, comments

api_router = APIRouter(prefix='/api')
for module in (auth, movies, events, recommendations, ops, ops_stream, library, billing, comments):
    api_router.include_router(module.router)
