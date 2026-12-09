from datetime import datetime
from typing import Literal
from pydantic import BaseModel
from .movies import Movie


class TopGenre(BaseModel):
    genre: str
    score: float


class Recs(BaseModel):
    items: list[Movie]
    top_genres: list[TopGenre]
    source: Literal['stream', 'personalized', 'popular']
    updated_at: datetime | None
