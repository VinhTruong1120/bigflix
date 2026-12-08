import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import get_settings
from app.schemas.ops import HDFS, NameNode, DataNode, Spark, Worker, Zookeeper, ZookeeperNode, Kafka, Broker
from app.services import ops_health, ops_hdfs, ops_spark, ops_offsets

SAMPLES = Path(__file__).resolve().parents[3] / 'docs/agents/samples'


def sample(name):
    return json.loads((SAMPLES / (name + '.json')).read_text())


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv('KAFKA_ENABLED', 'false')
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def transport(monkeypatch, handler):
    factory = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: factory(transport=httpx.MockTransport(handler), **kw))


@pytest.fixture
def health(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(ops_health.ops_zk, 'status', AsyncMock(return_value=Zookeeper(reachable=True, nodes=[
        ZookeeperNode(host=ops_hdfs.host(a), mode='follower', connections=1, avg_latency_ms=0)
        for a in settings.zk_hosts.split('/', 1)[0].split(',')])))
    monkeypatch.setattr(ops_health.ops_kafka, 'describe', AsyncMock(return_value=Kafka(reachable=True, brokers=[], topics=[])))
    monkeypatch.setattr(ops_health.ops_spark, 'status', AsyncMock(return_value=Spark(reachable=True, status='ALIVE', apps=[], workers=[
        Worker(host=h, state='ALIVE', cores=2, memory_mb=1800) for h in settings.spark_workers.split(',')])))
    monkeypatch.setattr(ops_health.ops_hdfs, 'status', AsyncMock(return_value=HDFS(reachable=True, namenode=NameNode(state='Operational'),
        datanodes=[DataNode(host=h, state='up') for h in settings.hdfs_datanodes.split(',')])))
    monkeypatch.setattr(ops_health, '_database', AsyncMock(return_value=True))
    monkeypatch.setattr(ops_health, '_tcp', AsyncMock(return_value=True))
    return settings


def test_health_lists_all_expected_nodes_even_when_down(health, monkeypatch):
    for module, name in [(ops_health.ops_zk, 'status'), (ops_health.ops_kafka, 'describe'),
                         (ops_health.ops_spark, 'status'), (ops_health.ops_hdfs, 'status')]:
        monkeypatch.setattr(module, name, AsyncMock(side_effect=OSError()))
    monkeypatch.setattr(ops_health, '_database', AsyncMock(return_value=False))
    monkeypatch.setattr(ops_health, '_tcp', AsyncMock(return_value=False))
    result = asyncio.run(ops_health.probe_all())
    assert len(result.nodes) == 13
    assert len({n.id for n in result.nodes}) == 13
    assert all(n.status == 'down' for n in result.nodes)
    assert result.overall == 'down'


def test_health_overall_degraded_when_one_broker_down(health, monkeypatch):
    async def tcp(address, port):
        return address != health.kafka_bootstrap.split(',')[0]
    monkeypatch.setattr(ops_health, '_tcp', tcp)
    result = asyncio.run(ops_health.probe_all())
    assert result.overall == 'degraded'
    assert next(n for n in result.nodes if n.id == 'kafka-broker-1').status == 'down'


def test_health_worker_degraded_when_master_alive_but_tcp_fails(health, monkeypatch):
    async def tcp(address, port):
        return port != 8081
    monkeypatch.setattr(ops_health, '_tcp', tcp)
    result = asyncio.run(ops_health.probe_all())
    assert result.overall == 'degraded'
    assert all(n.status == 'degraded' for n in result.nodes if n.role == 'worker')


def test_hdfs_parses_live_nodes_from_real_sample(monkeypatch):
    def handler(request):
        name = request.url.params['qry'].split('name=')[1]
        return httpx.Response(200, json=sample({'NameNodeInfo': 'namenode_info',
            'FSNamesystemState': 'fsnamesystem_state', 'FSNamesystem': 'fsnamesystem'}[name]))
    transport(monkeypatch, handler)
    result = asyncio.run(ops_hdfs.status())
    assert result.reachable
    assert result.namenode.files == 345 and result.namenode.blocks == 300
    assert result.namenode.used_bytes == 430342144
    assert result.namenode.capacity_bytes == 80967884800
    assert [n.state for n in result.datanodes] == ['up', 'up']
    assert result.datanodes[0].used_bytes == 215191552


@pytest.fixture
def admin(api_client):
    from app.models.users import User
    from app.security import create_token
    client, session = api_client
    user = User(username='p15-admin', password_hash='unused', is_admin=True)
    session.add(user)
    session.flush()
    return client, session, user, {'Authorization': 'Bearer ' + create_token(user.id)}


def test_hdfs_unreachable_returns_200_reachable_false(admin, monkeypatch):
    def fail(request):
        raise httpx.ConnectError('offline')
    transport(monkeypatch, fail)
    response = admin[0].get('/api/ops/hdfs', headers=admin[3])
    assert response.status_code == 200
    assert response.json()['reachable'] is False
    assert all(n['state'] == 'down' for n in response.json()['datanodes'])


def test_spark_executors_and_uptime_from_real_samples(monkeypatch):
    def handler(request):
        name = 'spark_master' if request.url.path == '/json/' else 'spark_executors' if request.url.path.endswith('/executors') else 'spark_applications'
        return httpx.Response(200, json=sample(name))
    transport(monkeypatch, handler)
    start = sample('spark_applications')[0]['attempts'][0]['startTimeEpoch'] / 1000
    monkeypatch.setattr(ops_spark.time, 'time', lambda: start + 123)
    result = asyncio.run(ops_spark.status())
    assert result.reachable and result.driver_reachable
    assert result.app_uptime_s == 123
    assert [e.id for e in result.executors] == ['1', '0']
    assert result.executors[0].completed_tasks == 98
    assert result.executors[0].gc_ms == 976
    assert result.executors[0].memory_total_mb == 455501414 / 1048576


def test_spark_driver_down_keeps_master_fields(monkeypatch):
    def handler(request):
        if request.url.path != '/json/':
            raise httpx.ConnectError('offline')
        return httpx.Response(200, json=sample('spark_master'))
    transport(monkeypatch, handler)
    result = asyncio.run(ops_spark.status())
    assert result.reachable and result.status == 'ALIVE' and len(result.workers) == 2
    assert not result.driver_reachable and result.app_uptime_s is None
    assert result.executors == []


@pytest.fixture
def offsets_clients(monkeypatch):
    from unittest.mock import Mock
    from aiokafka import TopicPartition
    consumer = SimpleNamespace(start=AsyncMock(), stop=AsyncMock(),
        topics=AsyncMock(return_value={'movie-events', 'recommendations'}),
        partitions_for_topic=Mock(return_value=None),
        end_offsets=AsyncMock(side_effect=lambda tps: {tp: 10 + tp.partition for tp in tps}))
    admin = SimpleNamespace(start=AsyncMock(), close=AsyncMock(),
        describe_topics=AsyncMock(side_effect=lambda topics: [
            {'topic': topic, 'error_code': 0, 'partitions': [
                {'partition': p, 'error_code': 0} for p in (0, 1)]} for topic in topics]),
        list_consumer_group_offsets=AsyncMock(return_value={
            TopicPartition('recommendations', p): SimpleNamespace(offset=8) for p in (0, 1)}))
    reader_factory = Mock(return_value=consumer)
    admin_factory = Mock(return_value=admin)
    monkeypatch.setattr(ops_offsets, '_consumer', None)
    monkeypatch.setattr(ops_offsets, '_admin', None)
    monkeypatch.setattr(ops_offsets, '_lock', asyncio.Lock())
    monkeypatch.setattr(ops_offsets, 'AIOKafkaConsumer', reader_factory)
    monkeypatch.setattr(ops_offsets, 'AIOKafkaAdminClient', admin_factory)
    return consumer, admin, reader_factory, admin_factory


def test_offsets_shape_and_unreachable_kafka(offsets_clients):
    consumer = offsets_clients[0]
    async def run():
        result = await ops_offsets.snapshot()
        assert result.topics['movie-events'][1].model_dump() == {'partition': 1, 'end_offset': 11}
        assert result.groups[0].lag == 5
        await ops_offsets.close()
        consumer.stop.assert_awaited_once()
        consumer.start.side_effect = OSError('offline')
        result = await ops_offsets.snapshot()
        assert result.topics == {'movie-events': [], 'recommendations': []}
        assert result.groups[0].lag is None
        assert consumer.stop.await_count == 2
    asyncio.run(run())


def test_offsets_reuses_client_between_calls(offsets_clients):
    consumer, admin, reader_factory, admin_factory = offsets_clients
    async def run():
        first, second = await asyncio.gather(ops_offsets.snapshot(), ops_offsets.snapshot())
        assert first.topics == second.topics
        reader_factory.assert_called_once()
        admin_factory.assert_called_once()
        consumer.start.assert_awaited_once()
        admin.start.assert_awaited_once()
        consumer.stop.assert_not_awaited()
        await ops_offsets.close()
        consumer.stop.assert_awaited_once()
        admin.close.assert_awaited_once()
    asyncio.run(run())


def test_offsets_lag_from_committed_groups(offsets_clients):
    from aiokafka import TopicPartition
    consumer, admin, *_ = offsets_clients
    async def run():
        result = await ops_offsets.snapshot()
        assert result.groups[0].lag == 5
        admin.list_consumer_group_offsets.assert_awaited_with('bigflix-be', partitions=[
            TopicPartition('recommendations', 0), TopicPartition('recommendations', 1)])
        for offsets in ({}, {TopicPartition('recommendations', 0): SimpleNamespace(offset=-1)},
                        {TopicPartition('recommendations', 0): SimpleNamespace(offset=8)}):
            admin.list_consumer_group_offsets.return_value = offsets
            assert (await ops_offsets.snapshot()).groups[0].lag is None
        await ops_offsets.close()
    asyncio.run(run())


def test_offsets_no_group_id_on_reader(offsets_clients):
    consumer, admin, reader_factory, _ = offsets_clients
    describe = admin.describe_topics.side_effect
    def metadata(topics):
        consumer.topics.assert_awaited_once()
        return describe(topics)
    admin.describe_topics.side_effect = metadata
    async def run():
        await ops_offsets.snapshot()
        assert reader_factory.call_args.kwargs['group_id'] is None
        assert reader_factory.call_args.kwargs['enable_auto_commit'] is False
        await ops_offsets.close()
    asyncio.run(run())


def test_offsets_returns_partial_when_one_topic_fails(offsets_clients):
    consumer = offsets_clients[0]
    async def ends(tps):
        if tps[0].topic == 'movie-events':
            raise OSError('topic unavailable')
        return {tp: 10 + tp.partition for tp in tps}
    consumer.end_offsets.side_effect = ends
    async def run():
        result = await ops_offsets.snapshot()
        assert result.topics['movie-events'] == []
        assert len(result.topics['recommendations']) == 2
        assert result.groups[0].lag == 5
        consumer.stop.assert_awaited_once()
        consumer.end_offsets.side_effect = lambda tps: {tp: 10 for tp in tps}
        assert len((await ops_offsets.snapshot()).topics['movie-events']) == 2
        assert consumer.start.await_count == 2
        await ops_offsets.close()
    asyncio.run(run())


def test_offsets_do_not_depend_on_partitions_for_topic(offsets_clients):
    consumer = offsets_clients[0]
    async def run():
        result = await ops_offsets.snapshot()
        assert all(len(partitions) == 2 for partitions in result.topics.values())
        assert result.groups[0].lag == 5
        consumer.partitions_for_topic.assert_not_called()
        await ops_offsets.close()
    asyncio.run(run())


def test_offsets_partitions_from_admin_describe(offsets_clients):
    from aiokafka import TopicPartition
    consumer, admin, *_ = offsets_clients
    admin.describe_topics.side_effect = lambda topics: [
        {'topic': topic, 'error_code': 0, 'partitions': [
            {'partition': p, 'error_code': 0} for p in (4, 2, 7)]} for topic in topics]
    async def run():
        result = await ops_offsets.snapshot()
        for topic, partitions in result.topics.items():
            admin.describe_topics.assert_any_await([topic])
            assert [p.model_dump() for p in partitions] == [
                {'partition': p, 'end_offset': 10 + p} for p in (2, 4, 7)]
            consumer.end_offsets.assert_any_await([TopicPartition(topic, p) for p in (2, 4, 7)])
        await ops_offsets.close()
    asyncio.run(run())


@pytest.mark.parametrize('failed_topic', ['movie-events', 'recommendations'])
def test_offsets_describe_error_on_one_topic_keeps_the_other(offsets_clients, failed_topic):
    consumer, admin, *_ = offsets_clients
    describe = admin.describe_topics.side_effect
    def metadata(topics):
        if topics == [failed_topic]:
            return [{'topic': failed_topic, 'error_code': 3, 'partitions': []}]
        return describe(topics)
    admin.describe_topics.side_effect = metadata
    async def run():
        result = await ops_offsets.snapshot()
        other = 'recommendations' if failed_topic == 'movie-events' else 'movie-events'
        assert result.topics[failed_topic] == []
        assert len(result.topics[other]) == 2
        assert result.groups[0].lag == (5 if other == 'recommendations' else None)
        assert consumer.end_offsets.await_count == 1
        consumer.stop.assert_awaited_once()
        admin.close.assert_awaited_once()
        await ops_offsets.close()
    asyncio.run(run())


@pytest.mark.parametrize('path', ['health', 'hdfs', 'kafka/offsets', 'spark'])
def test_ops_v2_requires_admin_403(admin, path):
    admin[2].is_admin = False
    admin[1].flush()
    assert admin[0].get('/api/ops/' + path, headers=admin[3]).status_code == 403
    assert admin[0].get('/api/ops/' + path).status_code == 401


def test_v2_deadlines_and_cleanup(monkeypatch):
    import time
    async def hang(*args, **kwargs):
        await asyncio.Event().wait()
    transport(monkeypatch, hang)
    consumer = SimpleNamespace(start=hang, stop=AsyncMock())
    monkeypatch.setattr(ops_offsets, 'AIOKafkaConsumer', lambda **kw: consumer)
    monkeypatch.setattr(ops_health, 'check_database', lambda: False)
    monkeypatch.setattr(ops_health.asyncio, 'open_connection', hang)
    async def run():
        return await asyncio.gather(ops_hdfs.status(), ops_spark.status(),
                                    ops_offsets.snapshot(), ops_health._tcp('offline', 8081))
    started = time.monotonic()
    hdfs, spark, offsets, tcp = asyncio.run(run())
    assert 4.7 <= time.monotonic() - started < 5.1
    assert not hdfs.reachable and not spark.reachable and not tcp
    assert offsets.groups[0].lag is None
    consumer.stop.assert_awaited_once()


def test_offsets_unreachable_returns_200(admin, monkeypatch):
    consumer = SimpleNamespace(start=AsyncMock(side_effect=OSError('offline')), stop=AsyncMock())
    monkeypatch.setattr(ops_offsets, 'AIOKafkaConsumer', lambda **kw: consumer)
    response = admin[0].get('/api/ops/kafka/offsets', headers=admin[3])
    assert response.status_code == 200
    assert response.json()['topics'] == {'movie-events': [], 'recommendations': []}
    assert response.json()['groups'] == [{'group': 'bigflix-be', 'lag': None}]
    consumer.stop.assert_awaited_once()


def test_health_all_up_is_ok(health):
    assert asyncio.run(ops_health.probe_all()).overall == 'ok'
