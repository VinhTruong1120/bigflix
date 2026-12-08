import asyncio
import json
import logging
import math
import re
import time
from collections import deque
from pydantic import ValidationError
from app.schemas.pipeline import Batch
from app.services.recommendations import Message
from app.schemas.recommendations import TopGenre

logger = logging.getLogger(__name__)


async def health_provider():
    from app.services.ops_health import probe_all
    return await probe_all()


class Pipeline:
    def __init__(self, health_provider=health_provider):
        self.batch_buffer = deque(maxlen=200)
        self.latency_buffer = deque(maxlen=500)
        self.subscribers = set()
        self.health_provider = health_provider
        self.health = None
        self.health_task = None
        self.health_ready = asyncio.Event()

    def subscribe(self):
        queue = asyncio.Queue(maxsize=100)
        self.subscribers.add(queue)
        return queue

    def unsubscribe(self, queue):
        self.subscribers.discard(queue)

    def publish(self, event_type, data):
        for queue in tuple(self.subscribers):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait((event_type, data))

    def record_rec(self, message, now_ms=None):
        try:
            rec = Message.model_validate(message)
            if not re.fullmatch(r'u[1-9][0-9]*', rec.user_id):
                return
            genres = []
            for genre, score in rec.top_genres:
                if not isinstance(genre, str) or type(score) not in (int, float) or not math.isfinite(score):
                    return
                genres.append(TopGenre(genre=genre, score=score).model_dump())
            now_ms = int(time.time() * 1000) if now_ms is None else now_ms
            latency = now_ms - rec.source_ts
        except (ValidationError, ValueError, TypeError):
            return
        self.latency_buffer.append(dict(ts=now_ms, latency_ms=latency))
        self.publish('rec', dict(ts=now_ms, user_id=rec.user_id, source_ts=rec.source_ts,
                                latency_ms=latency, top_genres=genres, movie_ids=rec.movie_ids))

    def record_batch(self, message):
        try:
            batch = Batch.model_validate(message).model_dump()
        except (ValidationError, TypeError, ValueError):
            return
        self.batch_buffer.append(batch)
        self.publish('batch', batch)

    def latency_summary(self):
        values = sorted(sample['latency_ms'] for sample in self.latency_buffer)
        def percentile(p):
            if not values:
                return 0
            position = (len(values) - 1) * p
            lo, hi = math.floor(position), math.ceil(position)
            return values[lo] + (values[hi] - values[lo]) * (position - lo)
        return dict(count=len(values), p50_ms=percentile(.5), p95_ms=percentile(.95),
                    max_ms=max(values) if values else 0, samples=list(self.latency_buffer)[-200:])

    def batches(self, limit=60):
        last = self.batch_buffer[-1]['ts'] if self.batch_buffer else None
        return dict(running=last is not None and 0 <= time.time() * 1000 - last < 60000,
                    last_seen_ts=last, items=list(self.batch_buffer)[-limit:])

    async def poll_health(self):
        try:
            result = await asyncio.wait_for(self.health_provider(), 3)
            current = result.model_dump() if hasattr(result, 'model_dump') else result
            previous = {node['id']: node['status'] for node in self.health['nodes']} if self.health else {}
            states = {node['id']: node['status'] for node in current['nodes']}
            changes = [dict(id=id, **{'from': previous.get(id), 'to': state})
                       for id, state in states.items() if previous.get(id) != state]
            self.health = dict(ts=current['ts'], changes=changes, nodes=current['nodes'])
            self.health_ready.set()
            if changes:
                self.publish('health', self.health)
        except Exception:
            logger.warning('Pipeline health probe unavailable')

    async def _poll_loop(self):
        while True:
            await self.poll_health()
            await asyncio.sleep(3)

    def start(self):
        if self.health_task is None:
            self.health = None
            self.health_ready = asyncio.Event()
            self.health_task = asyncio.create_task(self._poll_loop())

    async def stop(self):
        if self.health_task:
            self.health_task.cancel()
            await asyncio.gather(self.health_task, return_exceptions=True)
            self.health_task = None


pipeline = Pipeline()


async def pipeline_stream(service=pipeline):
    queue = service.subscribe()
    try:
        await service.health_ready.wait()
        initial_health = service.health
        yield f'event: health\ndata: {json.dumps(service.health)}\n\n'
        while True:
            try:
                event, data = await asyncio.wait_for(queue.get(), 15)
                # The initial snapshot may already be in the queue.
                if event == 'health' and data is initial_health:
                    continue
                yield f'event: {event}\ndata: {json.dumps(data)}\n\n'
            except TimeoutError:
                yield ': keepalive\n\n'
    finally:
        service.unsubscribe(queue)
