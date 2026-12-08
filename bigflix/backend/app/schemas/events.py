from typing import Literal
from pydantic import BaseModel


class EventIn(BaseModel):
    movie_id: int
    action: Literal['view', 'detail']


class EventAccepted(BaseModel):
    event_id: int


class Watch(BaseModel):
    ts: int
    user_id: int
    movie_id: int
    title: str
    partition: int | None
    offset: int | None
