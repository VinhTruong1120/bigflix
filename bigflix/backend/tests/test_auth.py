from datetime import datetime, timedelta, timezone
import secrets
import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from app.config import get_settings


def register(client):
    body = {'username': 'p06_' + secrets.token_hex(8), 'password': secrets.token_urlsafe(16)}
    return body, client.post('/api/auth/register', json=body)


def test_register_ok(api_client):
    from app.models.users import User
    from app.security import verify_password
    client, session = api_client
    body, response = register(client)
    assert response.status_code == 201
    assert set(response.json()) == {'id', 'username'}
    user = session.get(User, response.json()['id'])
    assert user.username == body['username'] and not user.is_admin
    assert user.password_hash != body['password']
    assert verify_password(body['password'], user.password_hash)


def test_register_duplicate_409(api_client):
    client, _ = api_client
    body, _ = register(client)
    assert client.post('/api/auth/register', json=body).status_code == 409
    assert client.post('/api/auth/login', json=body).status_code == 200


@pytest.mark.parametrize('password', ['', '12345'])
def test_register_short_password_422(api_client, password):
    client, _ = api_client
    assert client.post('/api/auth/register', json={'username': 'short', 'password': password}).status_code == 422


def test_login_wrong_password_401(api_client):
    client, _ = api_client
    body, _ = register(client)
    body['password'] += 'wrong'
    assert client.post('/api/auth/login', json=body).status_code == 401
    body['username'] += 'missing'
    assert client.post('/api/auth/login', json=body).status_code == 401


def test_me_requires_token_401(api_client):
    assert api_client[0].get('/api/me').status_code == 401


def test_me_expired_token_401(api_client):
    client, _ = api_client
    _, response = register(client)
    token = jwt.encode({'sub': str(response.json()['id']), 'exp': datetime.now(timezone.utc) - timedelta(seconds=1)}, get_settings().jwt_secret, algorithm='HS256')
    assert client.get('/api/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_login_and_me_header_and_query(api_client):
    client, _ = api_client
    body, response = register(client)
    login = client.post('/api/auth/login', json=body)
    assert login.status_code == 200
    assert login.json()['token_type'] == 'bearer'
    token = login.json()['access_token']
    expected = {**response.json(), 'is_admin': False}
    assert client.get('/api/me', headers={'Authorization': f'Bearer {token}'}).json() == expected
    assert client.get('/api/me', params={'token': token}).json() == expected


@pytest.mark.parametrize('kind', ['malformed', 'signature', 'missing_exp', 'unknown_user', 'bad_sub'])
def test_me_invalid_token_401(api_client, kind):
    client, _ = api_client
    claims = {'sub': '2147483647', 'exp': datetime.now(timezone.utc) + timedelta(minutes=1)}
    if kind == 'missing_exp':
        claims.pop('exp')
    if kind == 'bad_sub':
        claims['sub'] = 'oops'
    token = jwt.encode(claims, secrets.token_urlsafe(48) if kind == 'signature' else get_settings().jwt_secret, algorithm='HS256')
    if kind == 'malformed':
        token = 'bad'
    assert client.get('/api/me', params={'token': token}).status_code == 401


def test_require_admin_403_for_user(api_client):
    from app.deps import require_admin
    from app.security import create_token
    from app.models.users import User
    client, session = api_client
    _, response = register(client)
    user = session.get(User, response.json()['id'])
    probe = FastAPI()
    @probe.get('/admin')
    def admin(current=Depends(require_admin)):
        return {'id': current.id}
    from app.main import app
    probe.dependency_overrides.update(app.dependency_overrides)
    with TestClient(probe) as admin_client:
        headers = {'Authorization': f'Bearer {create_token(user.id)}'}
        assert admin_client.get('/admin', headers=headers).status_code == 403
        user.is_admin = True
        session.flush()
        assert admin_client.get('/admin', headers=headers).status_code == 200


def test_register_duplicate_constraint_409(api_client, monkeypatch):
    from app.repositories import users
    client, _ = api_client
    body, _ = register(client)
    # Simulate a concurrent registration passing the initial existence check.
    monkeypatch.setattr(users, 'by_username', lambda session, username: None)
    assert client.post('/api/auth/register', json=body).status_code == 409


def test_password_verification_rejects_invalid_hash():
    from app.security import verify_password
    assert not verify_password('example', 'invalid-hash')
