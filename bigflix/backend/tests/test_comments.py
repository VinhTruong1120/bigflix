import pytest
from app.deps import get_current_user
from app.main import app
from app.models.movies import Movie
from app.models.users import User


@pytest.fixture
def world(api_client):
    client, session = api_client
    alice = User(username='p22-alice', password_hash='x')
    bob = User(username='p22-bob', password_hash='x')
    admin = User(username='p22-admin', password_hash='x', is_admin=True)
    session.add_all([alice, bob, admin, Movie(id=-8201, title='P22 Film', avg_rating=5, n_ratings=1)])
    session.commit()

    def as_user(user):
        app.dependency_overrides[get_current_user] = lambda: user
        return client
    try:
        yield as_user, alice, bob, admin, session
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_post_and_list_newest_first_with_mine_flag(world):
    as_user, alice, bob, _, _ = world
    first = as_user(alice).post('/api/movies/-8201/comments', json={'body': '  Phim hay!  '})
    assert first.status_code == 201
    assert first.json()['body'] == 'Phim hay!' and first.json()['username'] == 'p22-alice' and first.json()['mine'] is True
    as_user(bob).post('/api/movies/-8201/comments', json={'body': 'Đồng ý'})
    page = as_user(alice).get('/api/movies/-8201/comments').json()
    assert page['total'] == 2
    assert [(c['body'], c['mine']) for c in page['items']] == [('Đồng ý', False), ('Phim hay!', True)]


def test_pagination(world):
    as_user, alice, *_ = world
    client = as_user(alice)
    for i in range(5):
        client.post('/api/movies/-8201/comments', json={'body': f'c{i}'})
    page = client.get('/api/movies/-8201/comments', params={'limit': 2, 'offset': 2}).json()
    assert page['total'] == 5 and [c['body'] for c in page['items']] == ['c2', 'c1']
    assert client.get('/api/movies/-8201/comments', params={'limit': 0}).status_code == 422


@pytest.mark.parametrize('body', ['', '   ', 'x' * 1001])
def test_invalid_body_422(world, body):
    as_user, alice, *_ = world
    assert as_user(alice).post('/api/movies/-8201/comments', json={'body': body}).status_code == 422


def test_unknown_movie_404(world):
    as_user, alice, *_ = world
    assert as_user(alice).get('/api/movies/-9999/comments').status_code == 404
    assert as_user(alice).post('/api/movies/-9999/comments', json={'body': 'hi'}).status_code == 404


def test_html_is_stored_verbatim_for_client_side_escaping(world):
    as_user, alice, *_ = world
    body = '<script>alert(1)</script>'
    assert as_user(alice).post('/api/movies/-8201/comments', json={'body': body}).json()['body'] == body


def test_delete_rules(world):
    as_user, alice, bob, admin, _ = world
    mine = as_user(alice).post('/api/movies/-8201/comments', json={'body': 'a'}).json()['id']
    assert as_user(bob).delete(f'/api/comments/{mine}').status_code == 403
    assert as_user(alice).delete(f'/api/comments/{mine}').json() == {'id': mine}
    assert as_user(alice).delete(f'/api/comments/{mine}').status_code == 404
    other = as_user(bob).post('/api/movies/-8201/comments', json={'body': 'b'}).json()['id']
    assert as_user(admin).delete(f'/api/comments/{other}').json() == {'id': other}
    assert as_user(alice).get('/api/movies/-8201/comments').json()['total'] == 0


def test_comment_carries_authors_rating_and_reaction(world):
    from app.models.library import Rating, Reaction
    as_user, alice, bob, _, session = world
    session.add_all([Rating(user_id=alice.id, movie_id=-8201, stars=4), Reaction(user_id=alice.id, movie_id=-8201, kind='like'),
                     Rating(user_id=bob.id, movie_id=-8201, stars=1)])
    session.commit()
    posted = as_user(alice).post('/api/movies/-8201/comments', json={'body': 'a'}).json()
    assert (posted['rating'], posted['reaction']) == (4, 'like')
    as_user(bob).post('/api/movies/-8201/comments', json={'body': 'b'})
    as_user(alice).post('/api/movies/-8201/comments', json={'body': 'c'})
    items = as_user(alice).get('/api/movies/-8201/comments').json()['items']
    assert [(c['username'], c['rating'], c['reaction']) for c in items] == [
        ('p22-alice', 4, 'like'), ('p22-bob', 1, None), ('p22-alice', 4, 'like')]
    assert as_user(alice).get('/api/movies/-8201/comments').json()['total'] == 3  # joins never duplicate rows


def test_comment_without_rating_has_nulls(world):
    as_user, alice, *_ = world
    posted = as_user(alice).post('/api/movies/-8201/comments', json={'body': 'x'}).json()
    assert (posted['rating'], posted['reaction']) == (None, None)
