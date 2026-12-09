from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class Movie(Base):
    __tablename__ = 'movies'
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String)
    year: Mapped[int | None]
    tmdb_id: Mapped[int | None]
    poster_path: Mapped[str | None]
    overview: Mapped[str | None]
    stream_id: Mapped[str | None]  # Internet Archive identifier of a freely licensed film
    stream_license: Mapped[str | None]
    stream_credit: Mapped[str | None]
    avg_rating: Mapped[float]
    n_ratings: Mapped[int]


class Genre(Base):
    __tablename__ = 'genres'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class MovieGenre(Base):
    __tablename__ = 'movie_genres'
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'), primary_key=True)
    genre_id: Mapped[int] = mapped_column(ForeignKey('genres.id'), primary_key=True)


class SimilarItem(Base):
    __tablename__ = 'similar_items'
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'), primary_key=True)
    rank: Mapped[int] = mapped_column(primary_key=True)
    similar_movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'))
    score: Mapped[float]
