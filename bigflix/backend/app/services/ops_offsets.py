import asyncio
import logging
import time

from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient
from app.config import get_settings
from app.schemas.ops import Offsets, PartitionOffset, GroupLag


_lock = asyncio.Lock()
_consumer = None
_admin = None
_log = logging.getLogger(__name__)


async def _close():
    global _consumer, _admin
    consumer, admin = _consumer, _admin
    _consumer = _admin = None
    # Reserve cleanup time inside the endpoint's five-second budget.
    try:
        async with asyncio.timeout(.15):
            await asyncio.gather(*(call() for call in (
                *([consumer.stop] if consumer is not None else []),
                *([admin.close] if admin is not None else []),
            )), return_exceptions=True)
    except TimeoutError:
        _log.warning('Kafka offsets client cleanup timed out')


async def close():
    async with _lock:
        await _close()


async def snapshot() -> Offsets:
    global _consumer, _admin
    result = Offsets(ts=int(time.time() * 1000), topics={'movie-events': [], 'recommendations': []},
                     groups=[GroupLag(group='bigflix-be')])
    try:
        async with asyncio.timeout(4.8):
            async with _lock:
                try:
                    if _consumer is None:
                        _consumer = AIOKafkaConsumer(bootstrap_servers=get_settings().kafka_bootstrap,
                            group_id=None, enable_auto_commit=False, request_timeout_ms=5000)
                        await _consumer.start()
                    await _consumer.topics()
                    if _admin is None:
                        _admin = AIOKafkaAdminClient(bootstrap_servers=get_settings().kafka_bootstrap,
                                                    request_timeout_ms=5000)
                        await _admin.start()

                    async def offsets(topic):
                        descriptions = await _admin.describe_topics([topic])
                        metadata = next((item for item in descriptions if item['topic'] == topic), None)
                        if metadata is None or metadata['error_code'] != 0:
                            raise ValueError(f'{topic}: metadata unavailable: {metadata}')
                        partitions = metadata['partitions']
                        if any(p['error_code'] != 0 for p in partitions):
                            raise ValueError(f'{topic}: partition metadata unavailable')
                        tps = [TopicPartition(topic, p['partition'])
                               for p in sorted(partitions, key=lambda p: p['partition'])]
                        ends = await _consumer.end_offsets(tps)
                        result.topics[topic] = [PartitionOffset(partition=tp.partition, end_offset=ends[tp]) for tp in tps]
                        return ends

                    values = await asyncio.gather(*(offsets(topic) for topic in result.topics), return_exceptions=True)
                    failed = any(isinstance(value, Exception) for value in values)
                    ends = values[1]
                    if isinstance(ends, dict) and ends:
                        try:
                            committed = await _admin.list_consumer_group_offsets('bigflix-be', partitions=list(ends))
                            if all(tp in committed and committed[tp].offset >= 0 for tp in ends):
                                result.groups[0].lag = sum(max(0, end - committed[tp].offset) for tp, end in ends.items())
                        except Exception:
                            _log.warning('Kafka group offsets unavailable', exc_info=True)
                            failed = True
                    if failed:
                        _log.warning('Kafka offsets partially unavailable; recreating clients on next request')
                        await _close()
                except BaseException:
                    await _close()
                    raise
    except Exception:
        _log.warning('Kafka offsets unavailable', exc_info=True)
    return result
