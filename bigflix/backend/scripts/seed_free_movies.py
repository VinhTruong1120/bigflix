"""Add openly licensed / public-domain films (streamed via Internet Archive embeds). Idempotent."""
import json
import logging
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import SessionLocal
from app.models.movies import Genre, Movie, MovieGenre

DATA = Path(__file__).with_name('free_movies.json')


def _tmdb_details(client: httpx.Client, settings: Settings, tmdb_id: int) -> dict:
    if not settings.tmdb_api_key:
        return {}
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)  # request URLs carry the api key
    try:
        response = client.get(f'{settings.tmdb_base_url.rstrip("/")}/movie/{tmdb_id}',
                              params={'api_key': settings.tmdb_api_key}, follow_redirects=False, timeout=10.0)
        return response.json() if response.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        return {}
    finally:
        logging.disable(previous)


def seed(session: Session, client: httpx.Client | None = None, films: list[dict] | None = None) -> int:
    films = films if films is not None else json.loads(DATA.read_text(encoding='utf-8'))
    settings = Settings()
    own = client is None
    client = client or httpx.Client()
    try:
        genres = {g.name: g.id for g in session.scalars(select(Genre))}
        for film in films:
            details = _tmdb_details(client, settings, film['tmdb_id'])
            movie = session.get(Movie, film['id'])
            if movie is None:
                movie = Movie(id=film['id'], title=film['title'], year=film['year'], tmdb_id=film['tmdb_id'],
                              avg_rating=0.0, n_ratings=0)
                session.add(movie)
            movie.title, movie.year, movie.tmdb_id = film['title'], film['year'], film['tmdb_id']
            movie.stream_id = film['archive_id']
            movie.stream_license = film['license']
            movie.stream_credit = film['credit']
            if details.get('vote_count'):
                movie.avg_rating = round(float(details.get('vote_average', 0)) / 2, 2)
                movie.n_ratings = int(details['vote_count'])
            path = details.get('poster_path')
            if movie.poster_path is None and isinstance(path, str) and path.startswith('/'):
                movie.poster_path = path
            session.flush()
            for name in film['genres']:
                if name in genres and session.get(MovieGenre, (movie.id, genres[name])) is None:
                    session.add(MovieGenre(movie_id=movie.id, genre_id=genres[name]))
        session.commit()
    finally:
        if own:
            client.close()
    return len(films)


def main() -> int:
    with SessionLocal() as session:
        print(f'seeded={seed(session)}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
