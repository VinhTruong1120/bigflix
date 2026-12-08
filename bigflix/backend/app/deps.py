import jwt
from fastapi import Depends, HTTPException, Query, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.config import get_settings
from app.db import get_session
from app.models.users import User
from app.repositories import users

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer),
    token: str | None = Query(None),
    session: Session = Depends(get_session),
) -> User:
    encoded = credentials.credentials if credentials else token
    unauthorized = HTTPException(401, 'Invalid or expired token', headers={'WWW-Authenticate': 'Bearer'})
    settings = get_settings()
    if not encoded or not settings.jwt_secret:
        raise unauthorized
    try:
        claims = jwt.decode(encoded, settings.jwt_secret, algorithms=['HS256'], options={'require': ['sub', 'exp']})
        user_id = int(claims['sub'])
        if not 0 < user_id <= 2147483647:
            raise ValueError
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized from None
    user = users.by_id(session, user_id)
    if user is None:
        raise unauthorized
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, 'Admin access required')
    return user
