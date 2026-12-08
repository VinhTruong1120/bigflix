import asyncio
import pytest
from sqlalchemy import select
from app.models.events import WatchEvent
from app.models.movies import Movie, Genre, MovieGenre
from app.models.users import User
from app.deps import get_current_user
from app.main import app


class FakeProducer:
    def __init__(self, down=False):
        self.sent = []
        self.down = down

    async def send(self, user_id, payload):
        if self.down:
            raise OSError('offline')
        self.sent.append((user_id, payload))
        return 2, 17


@pytest.fixture
def actor(api_client):
    client, session = api_client
    user = User(username='p07-user', password_hash='unused')
    session.add(user)
    session.add(Movie(id=-7001, title='P07 Saw', avg_rating=8, n_ratings=100))
    genre = Genre(name='P07 Horror')
    session.add(genre)
    session.flush()
    session.add(MovieGenre(movie_id=-7001, genre_id=genre.id))
    session.commit()
    app.dependency_overrides[get_current_user] = lambda: user
    producer = FakeProducer()
    app.state.producer = producer
    try:
        yield client, session, user, producer
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_event_saved_and_produced(actor):
    client, session, user, producer = actor
    response = client.post('/api/events', json={'movie_id': -7001, 'action': 'view'})
    assert response.status_code == 202
    row = session.get(WatchEvent, response.json()['event_id'])
    assert (row.kafka_partition, row.kafka_offset) == (2, 17)
    assert producer.sent == [(user.id, {'ts': int(row.ts.timestamp()*1000),
        'user_id': f'u{user.id}', 'movie_id': -7001, 'action': 'view', 'genres': ['P07 Horror']})]


def test_event_unknown_movie_404_nothing_produced(actor):
    client, session, user, producer = actor
    before = list(session.scalars(select(WatchEvent.id).where(WatchEvent.user_id == user.id)))
    assert client.post('/api/events', json={'movie_id': -7099, 'action': 'detail'}).status_code == 404
    assert not producer.sent
    assert list(session.scalars(select(WatchEvent.id).where(WatchEvent.user_id == user.id))) == before


def test_event_kafka_down_still_202_and_saved(actor):
    client, session, _, producer = actor
    producer.down = True
    response = client.post('/api/events', json={'movie_id': -7001, 'action': 'detail'})
    assert response.status_code == 202
    assert session.get(WatchEvent, response.json()['event_id']).kafka_offset is None


def test_saved_event_publishes_ops_watch(actor):
    from app.services.hub import hub
    client, _, user, _ = actor
    queue = hub.subscribe('ops-events')
    try:
        assert client.post('/api/events', json={'movie_id': -7001, 'action': 'detail'}).status_code == 202
        watch = queue.get_nowait()
        assert watch == {'ts': watch['ts'], 'user_id': user.id, 'movie_id': -7001,
                         'title': 'P07 Saw', 'partition': 2, 'offset': 17}
    finally:
        hub.unsubscribe('ops-events', queue)


def test_task3_routes_require_auth_and_ops_admin(api_client):
    client, _ = api_client
    for path in ['/api/recommendations', '/api/recommendations/stream', '/api/ops/events/stream']:
        assert client.get(path).status_code == 401
    assert client.post('/api/events', json={'movie_id': 8957, 'action': 'view'}).status_code == 401


def test_ops_stream_rejects_regular_user(actor):
    assert actor[0].get('/api/ops/events/stream').status_code == 403


def test_invalid_action_produces_nothing(actor):
    assert actor[0].post('/api/events', json={'movie_id': -7001, 'action': 'play'}).status_code == 422
    assert not actor[3].sent
