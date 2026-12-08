from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories import users
from app.schemas.auth import RegisterIn, LoginIn, UserOut, Token
from app.security import hash_password, verify_password, create_token


def register(session: Session, body: RegisterIn) -> UserOut:
    if users.by_username(session, body.username) is not None:
        raise HTTPException(409, 'Username already exists')
    try:
        user = users.create(session, body.username, hash_password(body.password))
    except users.DuplicateUsername:
        raise HTTPException(409, 'Username already exists') from None
    return UserOut(id=user.id, username=user.username)


def login(session: Session, body: LoginIn) -> Token:
    user = users.by_username(session, body.username)
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, 'Invalid credentials', headers={'WWW-Authenticate': 'Bearer'})
    return Token(access_token=create_token(user.id))
