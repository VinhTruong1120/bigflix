import pytest
from app.models.movies import Movie, Genre, MovieGenre, SimilarItem


@pytest.fixture
def catalog(api_client):
    client, session = api_client
    horror = Genre(name='P06 Horror')
    comedy = Genre(name='P06 Comedy')
    session.add_all([horror, comedy])
    session.flush()
    for id, title, year, rating, count, poster, genres in [
        (-6001, 'P06 Conjuring', 2013, 8.0, 100, None, [horror]),
        (-6002, 'P06 Comedy', 2020, 7.0, 200, '/sample.jpg', [comedy]),
        (-6003, 'P06 Mixed', None, 9.0, 50, None, [horror, comedy]),
    ]:
        session.add(Movie(id=id, title=title, year=year, avg_rating=rating, n_ratings=count, poster_path=poster))
        session.flush()
        session.add_all([MovieGenre(movie_id=id, genre_id=genre.id) for genre in genres])
    session.commit()
    return client, session


def test_movies_filter_genre_horror_only_horror(catalog):
    response = catalog[0].get('/api/movies', params={'genre': 'P06 Horror'})
    assert response.status_code == 200
    assert response.json()['total'] == 2
    assert all('P06 Horror' in movie['genres'] for movie in response.json()['items'])


def test_movies_search_q_conjuring(catalog):
    page = catalog[0].get('/api/movies?q=p06%20cOnJuRiNg').json()
    assert page['total'] == 1
    assert page['items'][0]['id'] == -6001


def test_movies_search_matches_inverted_movielens_title(catalog):
    client, session = catalog
    session.add(Movie(id=-6004, title='Matrix, The (1999)', year=1999, avg_rating=4.2, n_ratings=500, poster_path=None))
    session.commit()
    page = client.get('/api/movies', params={'q': 'The Matrix'}).json()
    assert page['total'] == 1
    assert page['items'][0]['id'] == -6004
    page_year = client.get('/api/movies', params={'q': 'matrix 1999'}).json()
    assert page_year['total'] == 1
    assert page_year['items'][0]['id'] == -6004


@pytest.mark.parametrize('params', [{'genre': 'P06 missing'}, {'q': 'P06 no match'}, {'genre': 'P06 Horror', 'q': 'P06 Comedy'}])
def test_movies_no_match_empty_total_0(catalog, params):
    assert catalog[0].get('/api/movies', params=params).json() == {'items': [], 'total': 0}


def test_movie_404(catalog):
    assert catalog[0].get('/api/movies/-6099').status_code == 404


def test_poster_url_null_when_missing(catalog):
    movie = catalog[0].get('/api/movies/-6001').json()
    assert movie == {'id': -6001, 'title': 'P06 Conjuring', 'year': 2013, 'genres': ['P06 Horror'], 'tmdb_id': None, 'poster_url': None, 'overview': None, 'is_free': False, 'avg_rating': 8.0, 'n_ratings': 100}
    assert catalog[0].get('/api/movies/-6002').json()['poster_url'] == 'https://image.tmdb.org/t/p/w342/sample.jpg'


def test_genres_counts_sum(catalog):
    from sqlalchemy import select, func
    response = catalog[0].get('/api/genres')
    assert response.status_code == 200
    counts = {item['name']: item['count'] for item in response.json()}
    assert counts['P06 Horror'] == counts['P06 Comedy'] == 2
    assert sum(counts.values()) == catalog[1].scalar(select(func.count()).select_from(MovieGenre))


@pytest.mark.parametrize('sort,expected', [('popular', [-6002, -6001, -6003]), ('rating', [-6002, -6003, -6001]), ('year', [-6002, -6001, -6003])])
def test_sort_and_pagination(catalog, sort, expected):
    client, _ = catalog
    page = client.get('/api/movies', params={'q': 'P06 ', 'sort': sort, 'limit': 2, 'offset': 1}).json()
    assert page['total'] == 3
    assert [item['id'] for item in page['items']] == expected[1:]
    assert client.get('/api/movies', params={'q': 'P06 ', 'offset': 10}).json() == {'items': [], 'total': 3}


@pytest.mark.parametrize('query', ['limit=0', 'offset=-1', 'sort=invalid'])
def test_invalid_query_422(catalog, query):
    assert catalog[0].get('/api/movies?' + query).status_code == 422


@pytest.mark.parametrize('q', ['P06 %', 'P06 _'])
def test_search_treats_wildcards_as_literal(catalog, q):
    assert catalog[0].get('/api/movies', params={'q': q}).json() == {'items': [], 'total': 0}


def test_movies_blank_genre_and_q_are_ignored(catalog):
    client = catalog[0]
    base = client.get('/api/movies').json()['total']
    assert client.get('/api/movies', params={'genre': '', 'q': ''}).json()['total'] == base
    assert client.get('/api/movies', params={'genre': ' ', 'q': 'P06'}).json()['total'] == client.get('/api/movies', params={'q': 'P06'}).json()['total']


@pytest.mark.parametrize('sort', ['popular', 'rating', 'year'])
def test_movies_with_poster_come_first(catalog, sort):
    ids = [item['id'] for item in catalog[0].get('/api/movies', params={'q': 'P06 ', 'sort': sort}).json()['items']]
    assert ids[0] == -6002  # the only movie with a poster leads every sort


def test_similar_returns_ranked_movies(catalog):
    client, session = catalog
    session.add_all([SimilarItem(movie_id=-6001, rank=1, similar_movie_id=-6003, score=0.9),
                     SimilarItem(movie_id=-6001, rank=2, similar_movie_id=-6002, score=0.8)])
    session.commit()
    response = client.get('/api/movies/-6001/similar')
    assert response.status_code == 200
    assert [m['id'] for m in response.json()] == [-6003, -6002]
    assert response.json()[1]['genres'] == ['P06 Comedy']
    assert [m['id'] for m in client.get('/api/movies/-6001/similar', params={'limit': 1}).json()] == [-6003]


def test_similar_empty_and_404(catalog):
    client, _ = catalog
    assert client.get('/api/movies/-6002/similar').json() == []
    assert client.get('/api/movies/-9999/similar').status_code == 404


def test_overview_fetched_once_and_cached(catalog, monkeypatch):
    client, session = catalog
    calls = []
    def fake(tmdb_id, client=None):
        calls.append(tmdb_id)
        return 'Nội dung phim.'
    monkeypatch.setattr('app.services.tmdb.fetch_overview', fake)
    session.get(Movie, -6001).tmdb_id = 123
    session.commit()
    assert client.get('/api/movies/-6001').json()['overview'] == 'Nội dung phim.'
    assert client.get('/api/movies/-6001').json()['overview'] == 'Nội dung phim.'
    assert calls == [123]


def test_overview_unavailable_is_not_cached(catalog, monkeypatch):
    client, session = catalog
    monkeypatch.setattr('app.services.tmdb.fetch_overview', lambda tmdb_id, client=None: None)
    assert client.get('/api/movies/-6001').json()['overview'] is None
    assert session.get(Movie, -6001).overview is None
