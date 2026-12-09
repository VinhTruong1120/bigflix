from datetime import datetime
from typing import Literal
from pydantic import BaseModel, field_validator

MAX_LENGTH = 1000


class CommentIn(BaseModel):
    body: str

    @field_validator('body')
    @classmethod
    def clean(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError('Bình luận không được để trống')
        if len(value) > MAX_LENGTH:
            raise ValueError(f'Bình luận tối đa {MAX_LENGTH} ký tự')
        return value


class CommentOut(BaseModel):
    id: int
    user_id: int
    username: str
    body: str
    created_at: datetime
    mine: bool
    rating: int | None = None
    reaction: Literal['like', 'dislike'] | None = None


class CommentPage(BaseModel):
    items: list[CommentOut]
    total: int


class Deleted(BaseModel):
    id: int
