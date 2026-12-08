from typing import Literal
from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    username: str
    password: str = Field(min_length=6)


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str


class Me(UserOut):
    is_admin: bool


class Token(BaseModel):
    access_token: str
    token_type: Literal['bearer'] = 'bearer'
