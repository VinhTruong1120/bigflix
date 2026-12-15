import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import delete

from app.config import get_settings
from app.models.events import WatchEvent
from app.models.metrics import PipelineMetric
from app.models.movies import Genre, Movie, MovieGenre
from app.models.users import User
from app.security import create_token
from app.services import ops_kafka, ops_zk, ops_spark


@pytest.fixture(autouse=True)
def disable_live_kafka(monkeypatch):
    monkeypatch.setenv('KAFKA_ENABLED', 'false')
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def admin(api_client):
    client, session = api_client
    user = User(username='p08-admin', password_hash='unused', is_admin=True)
    session.add(user)
    session.flush()
    return client, session, user


def headers(user):
    return {'Authorization': f'Bearer {create_token(user.id)}'}


@pytest.mark.parametrize('path', ['kafka', 'zookeeper', 'spark', 'metrics'])
def test_ops_requires_admin_403(admin, path):
    client, session, user = admin
    user.is_admin = False
    session.flush()
    assert client.get('/api/ops/' + path, headers=headers(user)).status_code == 403
    assert client.get('/api/ops/' + path).status_code == 401


class AdminFake:
    def __init__(self, **kwargs):
        assert kwargs['request_timeout_ms'] == 3000
        self.closed = False

    async def start(self):
        pass

    async def close(self):
        self.closed = True

    async def describe_cluster(self):
        return {'controller_id': 2, 'brokers': [
            {'node_id': 1, 'host': 'broker1', 'port': 9092},
            {'node_id': 2, 'host': 'broker2', 'port': 9092},
            {'node_id': 3, 'host': 'broker3', 'port': 9092}]}

    async def describe_topics(self):
        return [{'topic': 'movie-events', 'error_code': 0, 'partitions': [
            {'partition': 0, 'leader': 2, 'replicas': [1, 2, 3], 'isr': [1, 2], 'error_code': 0},
            {'partition': 1, 'leader': 1, 'replicas': [1, 2, 3], 'isr': [1, 2, 3], 'error_code': 0},
            {'partition': 2, 'leader': 2, 'replicas': [1, 2, 3], 'isr': [1, 2, 3], 'error_code': 0}]}]


def test_kafka_unreachable_returns_reachable_false_200(admin, monkeypatch):
    fake = AdminFake(request_timeout_ms=3000)
    fake.start = AsyncMock(side_effect=OSError('offline'))
    monkeypatch.setattr(ops_kafka, 'AIOKafkaAdminClient', lambda **kw: fake)
    response = admin[0].get('/api/ops/kafka', headers=headers(admin[2]))
    assert response.status_code == 200
    assert response.json() == {'reachable': False, 'brokers': [], 'topics': []}
    assert fake.closed


def test_kafka_marks_controller_and_leader_counts(monkeypatch):
    monkeypatch.setattr(ops_kafka, 'AIOKafkaAdminClient', AdminFake)
    result = asyncio.run(ops_kafka.describe())
    assert result.reachable
    assert [(b.is_controller, b.leader_partitions) for b in result.brokers] == [(False, 1), (True, 2), (False, 0)]
    assert result.topics[0].partitions[0].isr == [1, 2]


def test_kafka_hides_internal_topics(monkeypatch):
    class InternalTopicsFake(AdminFake):
        async def describe_topics(self):
            topics = await super().describe_topics()
            return [{'topic': '__consumer_offsets', 'partitions': [
                {'partition': 0, 'leader': 1, 'replicas': [1, 2, 3], 'isr': [1, 2, 3]},
                {'partition': 1, 'leader': 2, 'replicas': [1, 2, 3], 'isr': [1, 2, 3]},
            ]}, *topics]

    monkeypatch.setattr(ops_kafka, 'AIOKafkaAdminClient', InternalTopicsFake)
    result = asyncio.run(ops_kafka.describe())
    assert result.reachable
    assert [topic.name for topic in result.topics] == ['movie-events']
    assert len(result.topics[0].partitions) == 3
    assert [b.leader_partitions for b in result.brokers] == [2, 3, 0]


def test_zk_parses_mntr_sample(monkeypatch):
    monkeypatch.setattr(ops_zk, 'get_settings', lambda: SimpleNamespace(zk_hosts='zk1:2181,zk2:2181/kafka'))
    writers = []
    async def connect(host, port):
        assert port == 2181
        if host == 'zk2':
            raise OSError('offline')
        reader = asyncio.StreamReader()
        reader.feed_data(b'zk_version\t3.8.4\nzk_server_state\tleader\nzk_num_alive_connections\t12\nzk_avg_latency\t2.5\n')
        reader.feed_eof()
        writer = SimpleNamespace(write=lambda data: writers.append(data), drain=AsyncMock(), close=lambda: None, wait_closed=AsyncMock())
        return reader, writer
    monkeypatch.setattr(ops_zk.asyncio, 'open_connection', connect)
    result = asyncio.run(ops_zk.status())
    assert result.reachable
    assert result.nodes[0].model_dump() == {'host': 'zk1', 'mode': 'leader', 'connections': 12, 'avg_latency_ms': 2.5}
    assert result.nodes[1].mode == 'unreachable'
    assert writers == [b'mntr']


def test_spark_parses_master_json_sample(monkeypatch):
    def handler(request):
        assert request.url.path == '/json/'
        return httpx.Response(200, json={'status': 'ALIVE', 'workers': [{'host': 'worker1', 'state': 'ALIVE', 'cores': 2, 'memory': 1024}], 'activeapps': [{'name': 'recommender', 'state': 'RUNNING', 'cores': 4}]})
    factory = httpx.AsyncClient
    monkeypatch.setattr(ops_spark.httpx, 'AsyncClient', lambda **kw: factory(transport=httpx.MockTransport(handler), **kw))
    result = asyncio.run(ops_spark.status())
    assert result.reachable and result.status == 'ALIVE'
    assert result.workers[0].memory_mb == 1024
    assert result.apps[0].name == 'recommender' and result.apps[0].cores == 4


@pytest.mark.parametrize('service,path', [(ops_zk, 'zookeeper'), (ops_spark, 'spark')])
def test_service_down_returns_200(admin, monkeypatch, service, path):
    if path == 'zookeeper':
        monkeypatch.setattr(service.asyncio, 'open_connection', AsyncMock(side_effect=OSError('offline')))
    else:
        monkeypatch.setattr(service.httpx, 'AsyncClient', lambda **kw: (_ for _ in ()).throw(OSError('offline')))
    response = admin[0].get('/api/ops/' + path, headers=headers(admin[2]))
    assert response.status_code == 200 and response.json()['reachable'] is False


def test_metrics_events_per_minute_buckets(admin):
    client, session, user = admin
    session.execute(delete(WatchEvent))
    session.add(Movie(id=-8001, title='P08', n_ratings=7, avg_rating=4))
    session.flush()
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for ts in [now, now, now - timedelta(minutes=2), now - timedelta(minutes=61)]:
        session.add(WatchEvent(user_id=user.id, movie_id=-8001, action='view', ts=ts))
    session.flush()
    data = client.get('/api/ops/metrics', headers=headers(user)).json()['events']
    assert data['total'] == 4
    assert len(data['per_minute']) == 60
    assert sum(row['count'] for row in data['per_minute']) == 3
    assert data['per_minute'][-1]['count'] == 2
    assert data['per_minute'][-3]['count'] == 1
    assert data['per_minute'][-2]['count'] == 0


def test_metrics_als_from_table(admin):
    client, session, user = admin
    value = {
        'rmse': 0.815, 'mae': 0.631, 'rank': 20, 'max_iter': 8, 'reg': 0.1,
        'n_users': 100, 'n_movies': 5000, 'n_train': 1000, 'n_test': 110, 'train_seconds': 22.5,
        'benchmarks': [
            {'id': 'global_mean', 'name': 'Global Mean (μ)', 'rmse': 1.0607, 'mae': 0.8412, 'is_primary': False},
            {'id': 'als', 'name': 'Spark ALS (rank=20, reg=0.1)', 'rmse': 0.815, 'mae': 0.631, 'is_primary': True},
        ],
    }
    session.merge(PipelineMetric(key='als', value=value))
    genre = Genre(name='P08 genre')
    session.add(genre)
    session.add(Movie(id=-8002, title='P08 weighted', n_ratings=37, avg_rating=4))
    session.flush()
    session.add(MovieGenre(movie_id=-8002, genre_id=genre.id))
    session.flush()
    response = client.get('/api/ops/metrics', headers=headers(user))
    assert response.status_code == 200
    assert response.json()['als'] == value
    assert {'genre': 'P08 genre', 'count': 37} in response.json()['genre_distribution']


def test_backends_timeout_and_release_resources(monkeypatch):
    import time
    fake = AdminFake(request_timeout_ms=3000)
    async def hang(*args, **kwargs):
        await asyncio.Event().wait()
    fake.start = hang
    fake.close = AsyncMock()
    monkeypatch.setattr(ops_kafka, 'AIOKafkaAdminClient', lambda **kw: fake)
    monkeypatch.setattr(ops_zk, 'get_settings', lambda: SimpleNamespace(zk_hosts='zk1:2181,zk2:2181'))
    monkeypatch.setattr(ops_zk.asyncio, 'open_connection', hang)
    factory = httpx.AsyncClient
    monkeypatch.setattr(ops_spark.httpx, 'AsyncClient', lambda **kw: factory(transport=httpx.MockTransport(hang), **kw))
    async def run():
        return await asyncio.gather(ops_kafka.describe(), ops_zk.status(), ops_spark.status())
    started = time.monotonic()
    results = asyncio.run(run())
    assert 2.8 <= time.monotonic() - started < 3.5
    assert all(not result.reachable for result in results)
    fake.close.assert_awaited_once()


@pytest.mark.parametrize('body', [{}, {'status': 'ALIVE', 'workers': 'invalid', 'activeapps': []}])
def test_spark_malformed_response_degrades(monkeypatch, body):
    factory = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=body))
    monkeypatch.setattr(ops_spark.httpx, 'AsyncClient', lambda **kw: factory(transport=transport, **kw))
    assert not asyncio.run(ops_spark.status()).reachable
