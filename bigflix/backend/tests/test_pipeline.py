import asyncio
import json
import time
from types import SimpleNamespace
import pytest
from app.services.pipeline import Pipeline, pipeline_stream


@pytest.fixture(scope='session', autouse=True)
def no_live_pipeline_health():
    from app.services.pipeline import pipeline
    async def fake_health():
        return dict(ts=0, nodes=[])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pipeline, 'health_provider', fake_health)
        yield


def rec(source_ts=1000):
    return dict(user_id='u42', ts=1100, source_ts=source_ts,
                top_genres=[['Horror', 3.1]], movie_ids=[1, 2])


def batch(ts=None):
    return dict(ts=int(time.time()*1000) if ts is None else ts, batch_id=1,
                num_input_rows=3, input_rows_per_sec=1., processed_rows_per_sec=2.,
                batch_duration_ms=1500, state_rows=3)


def test_latency_summary_percentiles():
    service = Pipeline()
    for value in range(1, 101):
        service.record_rec(rec(), 1000 + value)
    result = service.latency_summary()
    assert (result['count'], result['p50_ms'], result['p95_ms'], result['max_ms']) == (100, 50.5, 95.05, 100)


def test_latency_empty_buffers_return_zeros():
    service = Pipeline()
    assert service.latency_summary() == dict(count=0, p50_ms=0, p95_ms=0, max_ms=0, samples=[])
    assert service.batches() == dict(running=False, last_seen_ts=None, items=[])


def test_record_rec_emits_rec_event_with_latency():
    service = Pipeline()
    queue = service.subscribe()
    service.record_rec(rec(), 1250)
    event, data = queue.get_nowait()
    assert event == 'rec'
    assert data == dict(ts=1250, user_id='u42', source_ts=1000, latency_ms=250,
                        top_genres=[dict(genre='Horror', score=3.1)], movie_ids=[1, 2])


def test_batches_running_flag_expires(monkeypatch):
    service = Pipeline()
    service.record_batch(batch(1000))
    monkeypatch.setattr('app.services.pipeline.time.time', lambda: 60.999)
    assert service.batches()['running']
    monkeypatch.setattr('app.services.pipeline.time.time', lambda: 61.)
    assert not service.batches()['running']


def test_ring_buffers_are_bounded():
    service = Pipeline()
    for i in range(1000):
        service.record_rec(rec(), 1000+i)
        service.record_batch(batch(i))
    assert len(service.latency_buffer) == 500
    assert len(service.batch_buffer) == 200
    assert len(service.latency_summary()['samples']) == 200
    assert len(service.batches(200)['items']) == 200


def test_slow_subscriber_drops_old_not_blocks_publisher():
    service = Pipeline()
    queue = service.subscribe()
    other = service.subscribe()
    for i in range(1000):
        service.publish('watch', {'i': i})
    assert queue.qsize() == other.qsize() == 100
    assert queue.get_nowait() == ('watch', {'i': 900})


def test_unsubscribe_on_disconnect_no_error_on_publish():
    async def check():
        service = Pipeline()
        service.health = dict(ts=1, nodes=[], changes=[])
        service.health_ready.set()
        stream = pipeline_stream(service)
        assert 'event: health' in await anext(stream)
        await stream.aclose()
        assert not service.subscribers
        service.publish('rec', {})
    asyncio.run(check())


def test_stream_metrics_consumer_ignores_malformed(monkeypatch):
    from app.kafka_io import StreamMetricsConsumer
    service = Pipeline()
    monkeypatch.setattr('app.services.pipeline.pipeline', service)
    clients = []
    class Fake:
        def __init__(self, topic, **kwargs):
            assert topic == 'stream-metrics'
            assert kwargs['group_id'] == 'bigflix-be-metrics'
            assert kwargs['auto_offset_reset'] == 'latest'
            assert kwargs['request_timeout_ms'] == 30000
            self.commits = 0
            self.stopped = False
            clients.append(self)
        async def start(self):
            if len(clients) == 1:
                raise OSError('offline')
        async def stop(self): self.stopped = True
        async def commit(self): self.commits += 1
        def __aiter__(self): return self.messages()
        async def messages(self):
            for value in [b'{', b'null', b'[]', b'{}', json.dumps(batch()).encode()]:
                yield SimpleNamespace(value=value)
            raise asyncio.CancelledError
    async def no_delay(seconds): pass
    monkeypatch.setattr('app.kafka_io.asyncio.sleep', no_delay)
    async def check():
        with pytest.raises(asyncio.CancelledError):
            await StreamMetricsConsumer(settings=SimpleNamespace(kafka_enabled=True, kafka_bootstrap='fake'), factory=Fake).run()
    asyncio.run(check())
    assert len(service.batch_buffer) == 1
    assert len(clients) == 2 and all(client.stopped for client in clients)
    assert clients[-1].commits == 5


def test_sse_requires_admin_403(api_client):
    from app.main import app
    from app.deps import get_current_user
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(is_admin=False)
    try:
        for route in ['pipeline/stream', 'stream/batches', 'latency']:
            assert api_client[0].get('/api/ops/' + route).status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_health_event_pushed_only_on_change():
    async def check():
        status = 'up'
        async def provider():
            return dict(ts=1, nodes=[dict(id='kafka-1', status=status)])
        service = Pipeline(provider)
        queue = service.subscribe()
        await service.poll_health()
        assert queue.get_nowait()[0] == 'health'
        await service.poll_health()
        assert queue.empty()
        status = 'down'
        await service.poll_health()
        _, data = queue.get_nowait()
        assert data['changes'] == [dict(id='kafka-1', **{'from': 'up', 'to': 'down'})]
        service.start()
        task = service.health_task
        service.start()
        assert service.health_task is task
        await service.stop()
        assert task.done()
    asyncio.run(check())
