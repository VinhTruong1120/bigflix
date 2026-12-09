import logging

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.movies import Movie
from scripts.fetch_posters import RateLimiter, clean_title, fetch_posters, main, search_posters


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv('TMDB_API_KEY', 'synthetic-test-token')
    monkeypatch.setenv('TMDB_BASE_URL', 'https://tmdb.invalid/3')
    engine = create_engine('sqlite://')
    Movie.__table__.create(engine)
    with Session(engine) as session:
        def add(id, poster=None, tmdb_id=10):
            movie = Movie(id=id, title='Test', tmdb_id=tmdb_id, poster_path=poster,
                          avg_rating=0, n_ratings=0)
            session.add(movie)
            session.commit()
            return movie
        yield session, add
    engine.dispose()


def test_fills_poster_path_from_response(setup):
    session, add = setup
    movie = add(1)
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'poster_path': '/poster.jpg'})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert fetch_posters(session, client, limit=1) == dict(updated=1, missing=0, skipped=0)
    session.expire_all()
    assert movie.poster_path == '/poster.jpg'
    assert len(requests) == 1
    assert requests[0].url.path == '/3/movie/10'
    assert requests[0].url.params['api_key'] == 'synthetic-test-token'


def test_404_leaves_null_and_continues(setup):
    session, add = setup
    first, second = add(1), add(2, tmdb_id=20)
    def handler(request):
        return (httpx.Response(404) if request.url.path.endswith('/10') else
                httpx.Response(200, json={'poster_path': '/second.jpg'}))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert fetch_posters(session, client) == dict(updated=1, missing=1, skipped=0)
    assert first.poster_path is None
    assert second.poster_path == '/second.jpg'


def test_skips_movies_already_cached(setup):
    session, add = setup
    movie = add(1, '/cached.jpg')
    add(2, tmdb_id=None)
    def handler(request):
        pytest.fail('Cached or unlinked movies must not make requests')
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert fetch_posters(session, client) == dict(updated=0, missing=0, skipped=2)
        assert fetch_posters(session, client, limit=0) == dict(updated=0, missing=0, skipped=0)
    assert movie.poster_path == '/cached.jpg'


def test_api_key_not_in_output(setup, capsys, caplog):
    session, add = setup
    add(1)
    calls = []
    now = [0.0]
    def sleep(seconds):
        now[0] += seconds
    limiter = RateLimiter(clock=lambda: now[0], sleep=sleep)
    def handler(request):
        calls.append(now[0])
        logging.getLogger('httpx').warning('request %s', request.url)
        raise httpx.ConnectError(str(request.url), request=request)
    with caplog.at_level(logging.DEBUG), httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert fetch_posters(session, client, rate_limiter=limiter) == dict(updated=0, missing=1, skipped=0)
    assert len(calls) == 4  # Initial request plus three retries.
    assert all(b - a >= 0.05 - 1e-10 for a, b in zip(calls, calls[1:]))
    assert 'synthetic-test-token' not in caplog.text + str(capsys.readouterr())
    assert main(['--limit', '0']) == 0
    assert 'synthetic-test-token' not in str(capsys.readouterr())


@pytest.mark.parametrize('title,expected', [
    ('Matrix, The (1999)', 'The Matrix'),
    ('Forrest Gump (1994)', 'Forrest Gump'),
    ('City of Lost Children, The (Cité des enfants perdus, La) (1995)', 'The City of Lost Children'),
    ('Amelie (Fabuleux destin d\'Amélie Poulain, Le) (2001)', 'Amelie'),
])
def test_clean_title(title, expected):
    assert clean_title(title) == expected


def _movie(session, id, title, year):
    movie = Movie(id=id, title=title, year=year, tmdb_id=1, poster_path=None, avg_rating=0, n_ratings=0)
    session.add(movie)
    session.commit()
    return movie


def test_search_fills_poster_by_title_and_year(setup):
    session, _ = setup
    movie = _movie(session, 1, 'Matrix, The (1999)', 1999)
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'results': [{'poster_path': '/m.jpg', 'release_date': '1999-03-31'}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert search_posters(session, client, rate_limiter=RateLimiter(sleep=lambda _: None)) == dict(updated=1, missing=0, skipped=0)
    session.expire_all()
    assert movie.poster_path == '/m.jpg'
    assert requests[0].url.path == '/3/search/movie'
    assert requests[0].url.params['query'] == 'The Matrix'
    assert requests[0].url.params['year'] == '1999'


def test_search_retries_without_year_and_rejects_wrong_year(setup):
    session, _ = setup
    good = _movie(session, 1, 'Some Film (2001)', 2001)
    bad = _movie(session, 2, 'Other Film (2001)', 2001)
    def handler(request):
        if request.url.params['query'] == 'Some Film':
            if 'year' in request.url.params:
                return httpx.Response(200, json={'results': []})
            return httpx.Response(200, json={'results': [{'poster_path': '/ok.jpg', 'release_date': '2001-05-01'}]})
        return httpx.Response(200, json={'results': [{'poster_path': '/wrong.jpg', 'release_date': '1950-01-01'}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        counts = search_posters(session, client, rate_limiter=RateLimiter(sleep=lambda _: None))
    session.expire_all()
    assert counts == dict(updated=1, missing=1, skipped=0)
    assert good.poster_path == '/ok.jpg'
    assert bad.poster_path is None


def test_search_skips_movies_with_poster_and_hides_key(setup, capsys, caplog):
    session, add = setup
    add(1, poster='/have.jpg')
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'results': []})
    caplog.set_level(logging.DEBUG)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert search_posters(session, client, rate_limiter=RateLimiter(sleep=lambda _: None)) == dict(updated=0, missing=0, skipped=0)
    assert requests == []
    assert 'synthetic-test-token' not in capsys.readouterr().out + caplog.text
