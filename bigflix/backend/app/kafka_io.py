import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from app.config import get_settings

logger = logging.getLogger(__name__)


class Producer(Protocol):
    async def start(self): ...
    async def stop(self): ...
    async def send(self, user_id: int, payload: dict) -> tuple[int, int]: ...


class Consumer(Protocol):
    async def run(self, on_message: Callable[[dict], Awaitable[None]]): ...


class EventProducer:
    def __init__(self, settings=None, factory=AIOKafkaProducer):
        self.settings = settings or get_settings()
        self.factory = factory
        self.client = None
        self.task = None

    async def start(self):
        if self.settings.kafka_enabled and self.task is None:
            self.task = asyncio.create_task(self._connect())

    async def _connect(self):
        delay = 1
        while True:
            client = None
            try:
                client = self.factory(bootstrap_servers=self.settings.kafka_bootstrap,
                                      acks='all', request_timeout_ms=30000)
                await asyncio.wait_for(client.start(), 45)
                self.client = client
                return
            except asyncio.CancelledError:
                if client is not None:
                    await client.stop()
                raise
            except Exception:
                logger.warning('Kafka producer unavailable; retrying')
                if client is not None:
                    try:
                        await client.stop()
                    except Exception:
                        logger.warning('Kafka producer cleanup failed')
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)

    async def send(self, user_id: int, payload: dict) -> tuple[int, int]:
        if self.client is None:
            raise ConnectionError('Kafka producer unavailable')
        result = await asyncio.wait_for(self.client.send_and_wait(
            'movie-events', key=f'u{user_id}'.encode(), value=json.dumps(payload).encode()), 3)
        return result.partition, result.offset

    async def stop(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        if self.client:
            await self.client.stop()
            self.client = None


class RecommendationConsumer:
    topic = 'recommendations'
    offset_reset = 'earliest'

    def __init__(self, group_id='bigflix-be', settings=None, factory=AIOKafkaConsumer):
        self.group_id = group_id
        self.settings = settings or get_settings()
        self.factory = factory

    async def run(self, on_message: Callable[[dict], Awaitable[None]]):
        if not self.settings.kafka_enabled:
            return
        delay = 1
        while True:
            client = None
            try:
                client = self.factory(self.topic, bootstrap_servers=self.settings.kafka_bootstrap,
                                      group_id=self.group_id, enable_auto_commit=False,
                                      auto_offset_reset=self.offset_reset, request_timeout_ms=30000)
                await asyncio.wait_for(client.start(), 45)
                delay = 1
                async for record in client:
                    try:
                        data = json.loads(record.value)
                    except (ValueError, TypeError, UnicodeDecodeError):
                        logger.warning('Ignoring invalid recommendation JSON')
                    else:
                        if self.topic == 'recommendations':
                            from app.services.pipeline import pipeline
                            pipeline.record_rec(data)
                        await on_message(data)
                    await client.commit()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning('Kafka recommendation consumer unavailable; retrying')
            finally:
                if client is not None:
                    try:
                        await client.stop()
                    except Exception:
                        logger.warning('Kafka consumer cleanup failed')
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)


class StreamMetricsConsumer(RecommendationConsumer):
    topic = 'stream-metrics'
    offset_reset = 'latest'

    def __init__(self, group_id='bigflix-be-metrics', settings=None, factory=AIOKafkaConsumer):
        super().__init__(group_id, settings, factory)

    async def run(self, on_message=None):
        from app.services.pipeline import pipeline
        async def receive(data):
            pipeline.record_batch(data)
            if on_message is not None:
                await on_message(data)
        await super().run(receive)
