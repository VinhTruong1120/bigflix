from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories import movies
from app.services import tmdb
from app.schemas.movies import Movie, MoviePage, GenreCount


def to_movie_out(row) -> Movie:
    return Movie(id=row.id, title=row.title, year=row.year,
                 genres=[genre if isinstance(genre, str) else genre.name for genre in getattr(row, 'genres', [])],
                 tmdb_id=row.tmdb_id,
                 poster_url=f'https://image.tmdb.org/t/p/w342{row.poster_path}' if row.poster_path else None,
                 avg_rating=row.avg_rating, n_ratings=row.n_ratings,
                 is_free=getattr(row, 'stream_id', None) is not None)


def _outputs(session: Session, rows) -> list[Movie]:
    genres = movies.genres_for_movies(session, [row.id for row in rows])
    return [to_movie_out(row).model_copy(update={'genres': genres[row.id]}) for row in rows]


def list_movies(session: Session, genre, q, sort, limit, offset, free=False) -> MoviePage:
    rows, total = movies.page(session, genre, q, sort, limit, offset, free)
    return MoviePage(items=_outputs(session, rows), total=total)


def get_movie(session: Session, movie_id: int) -> Movie:
    row = movies.by_id(session, movie_id)
    if row is None:
        raise HTTPException(404, 'Movie not found')
    if row.overview is None:  # lazy cache: fetch once from TMDB, '' = TMDB has none
        text = tmdb.fetch_overview(row.tmdb_id)
        if text is not None:
            row.overview = text
            session.commit()
    return _outputs(session, [row])[0].model_copy(update={'overview': row.overview or None})


def brief_movie(session: Session, movie_id: int) -> Movie:
    """Movie without the lazy TMDB overview fetch (for internal event publishing)."""
    row = movies.by_id(session, movie_id)
    if row is None:
        raise HTTPException(404, 'Movie not found')
    return _outputs(session, [row])[0]


def similar_movies(session: Session, movie_id: int, limit: int = 10) -> list[Movie]:
    if movies.by_id(session, movie_id) is None:
        raise HTTPException(404, 'Movie not found')
    return _outputs(session, movies.similar(session, movie_id, limit))


def list_genres(session: Session) -> list[GenreCount]:
    return [GenreCount(name=name, count=count) for name, count in movies.genre_counts(session)]
