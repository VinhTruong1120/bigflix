from fastapi import APIRouter
from . import auth, movies, events, recommendations, ops, ops_stream

api_router = APIRouter(prefix='/api')
for module in (auth, movies, events, recommendations, ops, ops_stream):
    api_router.include_router(module.router)
