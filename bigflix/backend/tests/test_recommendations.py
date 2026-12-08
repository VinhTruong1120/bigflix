import asyncio
from test_events import actor
from app.models.recommendations import UserRecommendation


def message(user_id):
    return {'user_id': f'u{user_id}', 'ts': 1767000000456,
            'movie_ids': [-7001, 8957, 39446, 103688], 'top_genres': [['Horror', 3.1]],
            'source_ts': 1767000000123}


def test_recs_popular_when_no_row(actor):
    client, session, user, _ = actor
    from app.repositories.recommendations import popular
    recs = client.get('/api/recommendations').json()
    assert recs['source'] == 'popular'
    assert [item['id'] for item in recs['items']] == [row.id for row in popular(session)]
    assert recs['updated_at'] is None


def test_recs_stream_source_after_message(actor):
    from app.services.recommendations import handle_message
    from app.services.hub import Hub
    client, session, user, _ = actor
    hub = Hub()
    queue = hub.subscribe(user.id)
    asyncio.run(handle_message(message(user.id), session, hub))
    recs = client.get('/api/recommendations').json()
    assert recs['source'] == 'stream'
    assert recs['top_genres'][0] == {'genre': 'Horror', 'score': 3.1}
    assert queue.get_nowait() == recs
    assert int(session.get(UserRecommendation, user.id).source_ts.timestamp()*1000) == 1767000000123


def test_recs_drop_unknown_movie_ids(actor):
    from app.services.recommendations import handle_message
    from app.services.hub import Hub
    client, session, user, _ = actor
    payload = message(user.id)
    payload['movie_ids'] = [-7001, -7099]
    asyncio.run(handle_message(payload, session, Hub()))
    assert [item['id'] for item in client.get('/api/recommendations').json()['items']] == [-7001]


def test_consumer_ignores_malformed_message(actor):
    from app.services.recommendations import handle_message
    from app.services.hub import Hub
    _, session, user, _ = actor
    for payload in [None, {}, {'user_id': 'broken'}, dict(message(user.id), source_ts='bad'),
                    dict(message(user.id), movie_ids=['bad'])]:
        asyncio.run(handle_message(payload, session, Hub()))
    assert session.get(UserRecommendation, user.id) is None


def test_consumer_decodes_skips_bad_json_and_commits():
    from types import SimpleNamespace
    from app.kafka_io import RecommendationConsumer
    class FakeConsumer:
        def __init__(self, *args, **kwargs):
            assert args == ('recommendations',)
            assert kwargs['group_id'] == 'bigflix-be'
            self.commits = 0
            self.stopped = False

        async def start(self): pass
        async def stop(self): self.stopped = True
        async def commit(self): self.commits += 1
        def __aiter__(self): return self
        async def __anext__(self):
            if self.commits == 0:
                return SimpleNamespace(value=b'not-json')
            if self.commits == 1:
                return SimpleNamespace(value=b'{"user_id":"u42"}')
            raise asyncio.CancelledError

    async def check():
        fake = FakeConsumer('recommendations', group_id='bigflix-be')
        received = []
        async def handler(data): received.append(data)
        consumer = RecommendationConsumer(settings=SimpleNamespace(kafka_enabled=True, kafka_bootstrap='fake'),
                                          factory=lambda *a, **kw: fake)
        task = asyncio.create_task(consumer.run(handler))
        await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled()
        assert received == [{'user_id': 'u42'}]
        assert fake.commits == 2
        assert fake.stopped
    asyncio.run(check())


def test_malformed_genres_and_unknown_user_are_ignored(actor):
    from app.services.recommendations import handle_message
    from app.services.hub import Hub
    _, session, user, _ = actor
    for bad in [[['Horror']], [['Horror', float('nan')]], [['Horror', 'bad']], [[1, 2]]]:
        asyncio.run(handle_message(dict(message(user.id), top_genres=bad), session, Hub()))
    asyncio.run(handle_message(message(2147483647), session, Hub()))
    assert session.get(UserRecommendation, user.id) is None


def test_consumer_reconnects_after_broker_error(monkeypatch):
    from types import SimpleNamespace
    from app.kafka_io import RecommendationConsumer
    clients, backoffs = [], []
    class Client:
        def __init__(self, *args, **kwargs):
            self.stopped = False
            clients.append(self)
        async def start(self):
            if len(clients) == 1:
                raise OSError('offline')
        async def stop(self): self.stopped = True
        def __aiter__(self): return self
        async def __anext__(self): raise asyncio.CancelledError
    async def sleep(delay): backoffs.append(delay)
    monkeypatch.setattr('app.kafka_io.asyncio.sleep', sleep)
    async def check():
        consumer = RecommendationConsumer(settings=SimpleNamespace(kafka_enabled=True, kafka_bootstrap='fake'),
                                          factory=Client)
        async def handler(data): raise AssertionError('No messages expected')
        task = asyncio.create_task(consumer.run(handler))
        await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled()
        assert len(clients) == 2 and all(client.stopped for client in clients)
        assert backoffs == [1]
    asyncio.run(check())
