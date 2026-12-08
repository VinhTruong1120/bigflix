from fastapi.testclient import TestClient

from app.main import app


def test_cors_preflight_allows_frontend_origin():
    with TestClient(app) as client:
        r = client.options('/api/auth/register', headers={
            'Origin': 'http://localhost:3000', 'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'content-type'})
    assert r.status_code == 200
    assert r.headers['access-control-allow-origin'] == 'http://localhost:3000'


def test_cors_rejects_unknown_origin():
    with TestClient(app) as client:
        r = client.options('/api/auth/register', headers={
            'Origin': 'http://evil.example', 'Access-Control-Request-Method': 'POST'})
    assert 'access-control-allow-origin' not in r.headers
