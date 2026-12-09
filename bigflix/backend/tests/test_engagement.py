import pytest
from sqlalchemy import select
from app.deps import get_current_user
from app.main import app
from app.models.events import WatchEvent
from app.models.movies import Genre, Movie, MovieGenre
from app.models.users import User
from app.services import ops_engagement


class Recorder:
    def __init__(self):
        self.sent = []

    async def send(self, user_id, payload):
        self.sent.append((user_id, payload))
        return 0, len(self.sent)


@pytest.fixture
def actor(api_client):
    client, session = api_client
    user = User(username='p23-user', password_hash='unused')
    horror, comedy = Genre(name='P23 Horror'), Genre(name='P23 Comedy')
    session.add_all([user, horror, comedy])
    session.flush()
    big = 10 ** 9
    movies = [(-9101, horror), (-9102, horror), (-9103, comedy), (-9104, comedy)]
    session.add_all([Movie(id=i, title=f'P23 Movie {i}', avg_rating=4, n_ratings=big - abs(i), tmdb_id=None, poster_path='/p23.jpg')
                     for i, _ in movies])
    session.flush()
    session.add_all([MovieGenre(movie_id=i, genre_id=g.id) for i, g in movies])
    session.commit()
    producer = Recorder()
    app.dependency_overrides[get_current_user] = lambda: user
    app.state.producer = producer
    try:
        yield client, session, user, producer
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_rating_and_reactions_are_published_to_kafka_and_stored(actor):
    client, session, user, producer = actor
    assert client.put('/api/movies/-9101/rating', json={'stars': 5}).status_code == 200
    assert client.put('/api/movies/-9101/reaction', json={'kind': 'like'}).status_code == 200
    assert client.put('/api/movies/-9103/reaction', json={'kind': 'dislike'}).status_code == 200
    actions = [(p['action'], p['movie_id'], p.get('value'), p['genres']) for _, p in producer.sent]
    assert actions == [('rate', -9101, 5.0, ['P23 Horror']), ('like', -9101, None, ['P23 Horror']),
                       ('dislike', -9103, None, ['P23 Comedy'])]
    assert all(uid == user.id and p['user_id'] == f'u{user.id}' for uid, p in producer.sent)
    rows = session.scalars(select(WatchEvent).where(WatchEvent.user_id == user.id).order_by(WatchEvent.id)).all()
    assert [(r.action, r.value, r.kafka_offset) for r in rows] == [('rate', 5.0, 1), ('like', None, 2), ('dislike', None, 3)]
    assert client.get('/api/history').json() == []  # behaviour events are not "views"


def test_rating_still_succeeds_when_kafka_is_down(actor):
    client, session, user, producer = actor

    async def broken(user_id, payload):
        raise ConnectionError('down')
    producer.send = broken
    assert client.put('/api/movies/-9101/rating', json={'stars': 4}).json()['rating'] == 4
    assert session.scalar(select(WatchEvent.kafka_offset).where(WatchEvent.user_id == user.id)) is None


def test_public_events_api_rejects_behaviour_actions(actor):
    client, _, _, _ = actor
    assert client.post('/api/events', json={'movie_id': -9101, 'action': 'like'}).status_code == 422


def test_recommendations_fall_back_to_popular_without_behaviour(actor):
    client, _, _, _ = actor
    body = client.get('/api/recommendations').json()
    assert body['source'] == 'popular' and body['top_genres'] == []


def test_personalized_recommendations_follow_likes_and_skip_seen(actor):
    client, _, _, _ = actor
    client.put('/api/movies/-9101/reaction', json={'kind': 'like'})
    client.put('/api/movies/-9103/reaction', json={'kind': 'dislike'})
    body = client.get('/api/recommendations').json()
    ids = [m['id'] for m in body['items']]
    assert body['source'] == 'personalized' and body['updated_at'] is None
    assert body['top_genres'][0]['genre'] == 'P23 Horror'
    assert -9101 not in ids and -9103 not in ids  # already liked / disliked
    assert ids[0] == -9102  # same genre as the liked film ranks first
    assert -9104 not in ids[:1]  # the disliked genre never leads


def test_low_rating_alone_gives_no_personalization(actor):
    client, _, _, _ = actor
    client.put('/api/movies/-9101/rating', json={'stars': 1})
    assert client.get('/api/recommendations').json()['source'] == 'popular'


@pytest.fixture
def admin(actor):
    _, session, user, _ = actor
    user.is_admin = True
    session.commit()
    return actor


def test_engagement_requires_admin(actor):
    client, _, _, _ = actor
    assert client.get('/api/ops/engagement').status_code == 403


def test_engagement_summary_counts_real_rows(admin):
    client, session, _, _ = admin
    client.put('/api/movies/-9101/rating', json={'stars': 5})
    client.put('/api/movies/-9101/reaction', json={'kind': 'like'})
    client.post('/api/events', json={'movie_id': -9101, 'action': 'view'})
    client.post('/api/events', json={'movie_id': -9102, 'action': 'view'})
    assert client.get('/api/ops/engagement').status_code == 200
    body = ops_engagement.summary(session, top=100000).model_dump(mode='json')
    assert body['totals']['ratings'] >= 1 and body['totals']['likes'] >= 1 and body['totals']['views'] >= 2
    assert len(body['views_per_day']) == 14 and body['views_per_day'][-1]['count'] >= 2
    assert {'id': -9101, 'title': 'P23 Movie -9101', 'views': 1} in body['top_movies']
    assert any(g['genre'] == 'P23 Horror' and g['views'] == 2 for g in body['top_genres'])
