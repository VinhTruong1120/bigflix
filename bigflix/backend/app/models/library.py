from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class Rating(Base):
    __tablename__ = 'ratings'
    __table_args__ = (CheckConstraint('stars BETWEEN 1 AND 5', name='valid_stars'),)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'), primary_key=True)
    stars: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Reaction(Base):
    __tablename__ = 'reactions'
    __table_args__ = (CheckConstraint("kind IN ('like', 'dislike')", name='valid_kind'),)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WatchlistItem(Base):
    __tablename__ = 'watchlist'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
