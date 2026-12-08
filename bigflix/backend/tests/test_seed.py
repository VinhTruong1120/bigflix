import pytest
from argon2 import PasswordHasher
from sqlalchemy import func, select
from app.db import SessionLocal
from app.models import Movie, Genre, MovieGenre, SimilarItem, PipelineMetric, User
from scripts.seed import seed


@pytest.fixture(scope='module', autouse=True)
def seeded():
    seed()


def counts(session):
    return [session.scalar(select(func.count()).select_from(model))
            for model in (Movie, Genre, MovieGenre, SimilarItem, PipelineMetric, User)]


def test_seed_loads_catalog():
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Movie)) == 5000
        assert 'Saw' in session.get(Movie, 8957).title
        genres = session.scalars(select(Genre.name).join(MovieGenre).where(MovieGenre.movie_id == 8957)).all()
        assert 'Horror' in genres
        assert session.scalar(select(func.count()).select_from(SimilarItem)) == 100000
        assert session.get(PipelineMetric, 'als').value['rmse'] == pytest.approx(0.815, abs=0.001)


def test_seed_idempotent():
    with SessionLocal() as session:
        before = counts(session)
    seed()
    with SessionLocal() as session:
        assert counts(session) == before


def test_admin_created_from_env():
    from app.config import Settings
    settings = Settings()
    with SessionLocal() as session:
        admin = session.scalar(select(User).where(User.username == settings.admin_username))
        assert admin.is_admin
        assert PasswordHasher().verify(admin.password_hash, settings.admin_password)
