import json
from pathlib import Path

import httpx
from sqlalchemy import select
from app.models.movies import Genre, Movie, MovieGenre
from scripts.seed_free_movies import seed

DATA = json.loads((Path(__file__).parents[1] / 'scripts' / 'free_movies.json').read_text(encoding='utf-8'))


def test_catalog_entries_are_well_formed():
    assert len(DATA) >= 10
    assert len({f['id'] for f in DATA}) == len(DATA) and len({f['archive_id'] for f in DATA}) == len(DATA)
    for film in DATA:
        assert film['id'] >= 9000000 and film['license'] and film['credit'] and film['genres']
        assert film['license_url'].startswith('https://creativecommons.org/')


def test_seed_is_idempotent_and_links_genres(api_client, monkeypatch):
    _, session = api_client
    monkeypatch.setenv('TMDB_API_KEY', 'synthetic-test-token')
    monkeypatch.setenv('TMDB_BASE_URL', 'https://tmdb.invalid/3')
    for name in ('P21 Animation', 'P21 Comedy'):
        session.add(Genre(name=name))
    session.flush()
    film = dict(DATA[0], id=-9100, genres=['P21 Animation', 'P21 Comedy', 'P21 Unknown'])
    def handler(request):
        return httpx.Response(200, json={'vote_average': 7.8, 'vote_count': 1234, 'poster_path': '/p.jpg'})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert seed(session, client, [film]) == 1
        assert seed(session, client, [film]) == 1
    movie = session.get(Movie, -9100)
    assert (movie.stream_id, movie.stream_license, movie.poster_path) == (film['archive_id'], 'CC BY 3.0', '/p.jpg')
    assert (movie.avg_rating, movie.n_ratings) == (3.9, 1234)
    assert len(list(session.scalars(select(MovieGenre).where(MovieGenre.movie_id == -9100)))) == 2
