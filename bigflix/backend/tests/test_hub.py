import asyncio
import pytest


@pytest.fixture(scope='session', autouse=True)
def no_live_kafka():
    from app.config import get_settings
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv('KAFKA_ENABLED', 'false')
        get_settings.cache_clear()
        yield
        get_settings.cache_clear()


def test_hub_unsubscribe_on_disconnect_no_error_on_publish():
    from app.services.hub import Hub, event_stream
    async def check():
        hub = Hub()
        stream = event_stream(hub, 42, 'recommendations')
        first = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        hub.publish(42, {'source': 'stream'})
        assert 'event: recommendations' in await first
        await stream.aclose()
        assert not hub.subscribers
        hub.publish(42, {})
    asyncio.run(check())


def test_hub_isolates_users_and_bounds_slow_clients():
    from app.services.hub import Hub
    hub = Hub()
    one, other = hub.subscribe(1), hub.subscribe(2)
    for i in range(200):
        hub.publish(1, {'i': i})
    assert other.empty()
    assert one.qsize() <= 100


def test_producer_retries_startup_and_serializes_contract(monkeypatch):
    import json
    from types import SimpleNamespace
    from app.kafka_io import EventProducer
    clients = []
    class Client:
        def __init__(self, **kwargs):
            assert kwargs['acks'] == 'all'
            self.stopped = False
            clients.append(self)
        async def start(self):
            if len(clients) == 1:
                raise OSError('offline')
        async def stop(self): self.stopped = True
        async def send_and_wait(self, topic, key, value):
            assert topic == 'movie-events' and key == b'u42'
            assert json.loads(value) == {'movie_id': 8957}
            return SimpleNamespace(partition=1, offset=9)
    async def no_delay(seconds): pass
    monkeypatch.setattr('app.kafka_io.asyncio.sleep', no_delay)
    async def check():
        producer = EventProducer(SimpleNamespace(kafka_enabled=True, kafka_bootstrap='fake'), Client)
        await producer.start()
        await producer.task
        assert clients[0].stopped
        assert await producer.send(42, {'movie_id': 8957}) == (1, 9)
        await producer.stop()
        assert all(client.stopped for client in clients)
    asyncio.run(check())


def test_lifespan_starts_with_broker_unreachable_and_cleans_up(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    import app.main as main
    from app.kafka_io import EventProducer, RecommendationConsumer
    clients = []
    class Offline:
        def __init__(self, *args, **kwargs):
            self.stopped = False
            clients.append(self)
        async def start(self): raise OSError('offline')
        async def stop(self): self.stopped = True
    settings = SimpleNamespace(kafka_enabled=True, kafka_bootstrap='fake')
    monkeypatch.setattr(main, 'EventProducer', lambda: EventProducer(settings, Offline))
    monkeypatch.setattr(main, 'RecommendationConsumer', lambda: RecommendationConsumer(settings=settings, factory=Offline))
    with TestClient(main.app) as client:
        assert client.get('/api/health').status_code == 200
    assert clients and all(item.stopped for item in clients)


def test_disabled_kafka_never_constructs_clients():
    from types import SimpleNamespace
    from app.kafka_io import EventProducer, RecommendationConsumer
    def forbidden(*args, **kwargs): raise AssertionError('No Kafka client allowed')
    async def check():
        settings = SimpleNamespace(kafka_enabled=False)
        producer = EventProducer(settings, forbidden)
        await producer.start()
        assert producer.task is None
        with pytest.raises(ConnectionError):
            await producer.send(42, {})
        await RecommendationConsumer(settings=settings, factory=forbidden).run(forbidden)
        await producer.stop()
    asyncio.run(check())
