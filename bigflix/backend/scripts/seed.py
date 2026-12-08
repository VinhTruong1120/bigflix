"""Load staged MovieLens/ALS data; run after alembic upgrade head."""
import csv
import json
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import pyarrow.parquet as pq
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from app.config import Settings
from app.db import SessionLocal
from app.models import Movie, Genre, MovieGenre, SimilarItem, PipelineMetric, User


def upsert(session, model, rows, keys, update=()):
    for start in range(0, len(rows), 1000):
        statement = insert(model).values(rows[start:start + 1000])
        if update:
            statement = statement.on_conflict_do_update(
                index_elements=keys, set_={key: getattr(statement.excluded, key) for key in update})
        else:
            statement = statement.on_conflict_do_nothing(index_elements=keys)
        session.execute(statement)


def optional_int(value):
    return int(float(value)) if value and value.lower() != 'nan' else None


def seed():
    settings = Settings()
    if not settings.admin_username or len(settings.admin_password) < 6:
        raise ValueError('Set ADMIN_USERNAME and ADMIN_PASSWORD (at least 6 characters)')
    data = settings.data_dir
    with (data / 'catalog.csv').open(newline='', encoding='utf-8') as source:
        catalog = list(csv.DictReader(source))
    similar = pq.read_table(data / 'similar_items.parquet').to_pylist()
    metrics = json.loads((data / 'als_metrics.json').read_text())
    movies = [dict(id=int(row['movieId']), title=row['title'], year=optional_int(row['year']),
                   tmdb_id=optional_int(row['tmdbId']), avg_rating=float(row['avg_rating']),
                   n_ratings=int(row['n_ratings'])) for row in catalog]
    names = sorted({genre for row in catalog for genre in row['genres_str'].split('|') if genre})
    similarities = [dict(movie_id=int(row['movieId']), rank=rank,
                         similar_movie_id=int(item['movieId']), score=float(item['score']))
                    for row in similar for rank, item in enumerate(row['similar'], 1)]
    with SessionLocal.begin() as session:
        upsert(session, Movie, movies, ['id'], ['title', 'year', 'tmdb_id', 'avg_rating', 'n_ratings'])
        upsert(session, Genre, [dict(name=name) for name in names], ['name'])
        genre_ids = dict(session.execute(select(Genre.name, Genre.id)).all())
        links = [dict(movie_id=int(row['movieId']), genre_id=genre_ids[genre])
                 for row in catalog for genre in row['genres_str'].split('|') if genre]
        upsert(session, MovieGenre, links, ['movie_id', 'genre_id'])
        upsert(session, SimilarItem, similarities, ['movie_id', 'rank'], ['similar_movie_id', 'score'])
        upsert(session, PipelineMetric, [dict(key='als', value=metrics)], ['key'], ['value'])
        admin = session.scalar(select(User).where(User.username == settings.admin_username))
        if admin is None:
            session.add(User(username=settings.admin_username,
                             password_hash=PasswordHasher().hash(settings.admin_password), is_admin=True))
        else:
            admin.is_admin = True
            try:
                PasswordHasher().verify(admin.password_hash, settings.admin_password)
            except VerifyMismatchError:
                admin.password_hash = PasswordHasher().hash(settings.admin_password)
    print(f'Seeded {len(movies)} movies, {len(similarities)} similarities, ALS metrics and admin')


if __name__ == '__main__':
    seed()
