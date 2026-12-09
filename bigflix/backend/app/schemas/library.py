from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.movies import Movie


class RatingIn(BaseModel):
    stars: int = Field(ge=1, le=5)


class ReactionIn(BaseModel):
    kind: Literal['like', 'dislike']


class MyState(BaseModel):
    rating: int | None
    reaction: Literal['like', 'dislike'] | None
    in_watchlist: bool


class HistoryItem(BaseModel):
    movie: Movie
    last_viewed_at: datetime
    views: int
