import secrets
import pytest


@pytest.fixture(scope='session', autouse=True)
def admin_environment():
    with pytest.MonkeyPatch.context() as env:
        env.setenv('ADMIN_USERNAME', 'p05_test_admin')
        env.setenv('ADMIN_PASSWORD', secrets.token_urlsafe(24))
        yield


@pytest.fixture
def api_client(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session
    from app.config import get_settings
    from app.db import engine, get_session
    from app.main import app
    monkeypatch.setenv('JWT_SECRET', secrets.token_urlsafe(48))
    get_settings.cache_clear()
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode='create_savepoint') as session:
            def override_session():
                yield session
            app.dependency_overrides[get_session] = override_session
            try:
                with TestClient(app) as client:
                    yield client, session
            finally:
                app.dependency_overrides.pop(get_session, None)
                transaction.rollback()
                get_settings.cache_clear()
