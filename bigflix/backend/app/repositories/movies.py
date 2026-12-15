from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.movies import Movie, Genre, MovieGenre, SimilarItem


def page(session: Session, genre: str | None, q: str | None, sort: str,
         limit: int, offset: int, free: bool = False) -> tuple[list[Movie], int]:
    statement = select(Movie)
    if free:
        statement = statement.where(Movie.stream_id.is_not(None))
    genre, q = (genre or '').strip() or None, (q or '').strip() or None  # UI sends empty params
    if genre is not None:
        statement = statement.where(Movie.id.in_(select(MovieGenre.movie_id).join(Genre).where(Genre.name == genre)))
    if q is not None:
        for token in q.split()[:8]:
            statement = statement.where(Movie.title.icontains(token, autoescape=True))
    total = session.scalar(select(func.count()).select_from(statement.subquery()))
    ordering = {'popular': [Movie.n_ratings.desc(), Movie.avg_rating.desc()],
                'rating': [Movie.avg_rating.desc(), Movie.n_ratings.desc()],
                'year': [Movie.year.desc().nulls_last()]}[sort]
    rows = session.scalars(statement.order_by(Movie.poster_path.is_(None), *ordering, Movie.id).limit(limit).offset(offset)).all()
    return list(rows), total


def similar(session: Session, movie_id: int, limit: int = 10) -> list[Movie]:
    ids = list(session.scalars(select(SimilarItem.similar_movie_id).where(SimilarItem.movie_id == movie_id)
                               .order_by(SimilarItem.rank).limit(limit)))
    rows = {row.id: row for row in session.scalars(select(Movie).where(Movie.id.in_(ids)))}
    return [rows[i] for i in ids if i in rows]


def by_id(session: Session, movie_id: int) -> Movie | None:
    return session.get(Movie, movie_id)


def genres_for_movies(session: Session, movie_ids: list[int]) -> dict[int, list[str]]:
    result = {movie_id: [] for movie_id in movie_ids}
    if movie_ids:
        for movie_id, name in session.execute(select(MovieGenre.movie_id, Genre.name).join(Genre).where(MovieGenre.movie_id.in_(movie_ids)).order_by(Genre.name)):
            result[movie_id].append(name)
    return result


def genre_counts(session: Session):
    return session.execute(select(Genre.name, func.count(MovieGenre.movie_id)).outerjoin(MovieGenre).group_by(Genre.id, Genre.name).order_by(Genre.name)).all()
