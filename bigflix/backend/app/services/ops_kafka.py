import asyncio
from collections import Counter

from aiokafka.admin import AIOKafkaAdminClient
from app.config import get_settings
from app.schemas.ops import Broker, Kafka, Partition, Topic


async def describe() -> Kafka:
    client = None
    deadline = asyncio.get_running_loop().time() + 3
    try:
        async with asyncio.timeout(3):
            try:
                client = AIOKafkaAdminClient(
                    bootstrap_servers=get_settings().kafka_bootstrap,
                    request_timeout_ms=3000,
                )
                await client.start()
                cluster = await client.describe_cluster()
                metadata = await client.describe_topics()
                topics = [Topic(name=t['topic'], partitions=[Partition(
                    id=p['partition'], leader=p['leader'], replicas=p['replicas'], isr=p['isr'],
                ) for p in t['partitions']]) for t in metadata]
                leaders = Counter(p.leader for t in topics for p in t.partitions)
                brokers = [Broker(
                    id=b['node_id'], host=b['host'], port=b['port'],
                    is_controller=b['node_id'] == cluster.get('controller_id'),
                    leader_partitions=leaders[b['node_id']],
                ) for b in cluster['brokers']]
                return Kafka(reachable=True, brokers=brokers, topics=[
                    t for t in topics if not t.name.startswith('__')
                ])
            finally:
                if client is not None:
                    await asyncio.wait_for(
                        client.close(),
                        timeout=max(0.001, deadline - asyncio.get_running_loop().time()),
                    )
    except Exception:
        return Kafka(reachable=False, brokers=[], topics=[])
