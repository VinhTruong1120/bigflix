from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from app.config import get_settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def create_token(user_id: int) -> str:
    settings = get_settings()
    if not settings.jwt_secret:
        raise RuntimeError('JWT_SECRET must be configured')
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub': str(user_id), 'iat': now,
                       'exp': now + timedelta(minutes=settings.jwt_expire_minutes)},
                      settings.jwt_secret, algorithm='HS256')
