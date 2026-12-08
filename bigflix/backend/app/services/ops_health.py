import asyncio
import time
from urllib.parse import urlsplit

from app.config import get_settings
from app.db import check_database
from app.schemas.ops import HealthOut, HealthNode
from app.services import ops_hdfs, ops_spark, ops_zk, ops_kafka


async def _tcp(address: str, default_port: int) -> bool:
    writer = None
    deadline = asyncio.get_running_loop().time() + 3
    try:
        async with asyncio.timeout(3):
            try:
                parsed = urlsplit('//' + address)
                _, writer = await asyncio.open_connection(parsed.hostname, parsed.port or default_port)
                return True
            finally:
                if writer is not None:
                    writer.close()
                    await asyncio.wait_for(writer.wait_closed(), max(.001, deadline - asyncio.get_running_loop().time()))
    except Exception:
        return False


async def _database():
    try:
        async with asyncio.timeout(3):
            return await asyncio.to_thread(check_database)
    except Exception:
        return False


async def probe_all() -> HealthOut:
    settings = get_settings()
    addresses = lambda value: [a.strip() for a in value.split(',') if a.strip()]
    brokers = addresses(settings.kafka_bootstrap)
    workers = addresses(settings.spark_workers)
    zk_addresses = addresses(settings.zk_hosts.split('/', 1)[0])
    results = await asyncio.gather(ops_zk.status(), ops_kafka.describe(), ops_spark.status(),
        ops_hdfs.status(), _database(),
        *(_tcp(a, 9092) for a in brokers), *(_tcp(a, 8081) for a in workers), return_exceptions=True)
    zk, kafka, spark, hdfs, db = results[:5]
    nodes = []
    def add(id, system, role, host, status, detail=''):
        nodes.append(HealthNode(id=id, system=system, role=role, host=host, status=status, detail=detail))
    for i, address in enumerate(zk_addresses, 1):
        h = ops_hdfs.host(address)
        node = next((n for n in getattr(zk, 'nodes', []) if n.host == h), None)
        up = node is not None and node.mode != 'unreachable'
        add(f'zk-node{i}', 'zookeeper', 'node', h, 'up' if up else 'down', node.mode if up else '')
    for i, address in enumerate(brokers, 1):
        h = ops_hdfs.host(address)
        broker = next((b for b in getattr(kafka, 'brokers', []) if b.host == h), None)
        add(f'kafka-broker-{i}', 'kafka', 'broker', h, 'up' if results[4+i] is True else 'down',
            f'broker {broker.id}, controller={broker.is_controller}' if broker else '')
    add('spark-master', 'spark', 'master', ops_hdfs.host(settings.spark_master_url),
        'up' if getattr(spark, 'status', '') == 'ALIVE' else 'down')
    for i, address in enumerate(workers, 1):
        h = ops_hdfs.host(address)
        alive = any(w.host == h and w.state == 'ALIVE' for w in getattr(spark, 'workers', []))
        tcp = results[4+len(brokers)+i] is True
        add(f'spark-worker-{i}', 'spark', 'worker', h,
            'up' if alive and tcp else 'degraded' if alive or tcp else 'down',
            f'master_alive={alive}, tcp_8081={tcp}')
    add('hdfs-namenode', 'hdfs', 'namenode', ops_hdfs.host(settings.hdfs_namenode_url),
        'up' if getattr(hdfs, 'reachable', False) else 'down')
    for i, address in enumerate(addresses(settings.hdfs_datanodes), 1):
        h = ops_hdfs.host(address)
        up = any(n.host == h and n.state == 'up' for n in getattr(hdfs, 'datanodes', []))
        add(f'hdfs-datanode-{i}', 'hdfs', 'datanode', h, 'up' if up else 'down')
    add('postgres', 'postgres', 'database', urlsplit(settings.database_url).hostname or 'postgres', 'up' if db is True else 'down')
    overall = 'ok'
    if any(n.status != 'up' for n in nodes):
        overall = 'degraded'
    if any(all(n.status == 'down' for n in nodes if n.system == system) for system in {n.system for n in nodes}):
        overall = 'down'
    return HealthOut(ts=int(time.time() * 1000), overall=overall, nodes=nodes)
