from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.users import User


class DuplicateUsername(Exception):
    pass


def by_username(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(User.username == username))


def by_id(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def create(session: Session, username: str, password_hash: str) -> User:
    user = User(username=username, password_hash=password_hash, is_admin=False)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if getattr(error.orig, 'sqlstate', None) == '23505':
            raise DuplicateUsername from error
        raise
    session.refresh(user)
    return user
