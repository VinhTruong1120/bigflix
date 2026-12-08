import asyncio
import json
from urllib.parse import urlsplit

import httpx
from app.config import get_settings
from app.schemas.ops import HDFS, NameNode, DataNode


def host(address: str) -> str:
    return urlsplit(address if '://' in address else '//' + address).hostname or address


async def status() -> HDFS:
    settings = get_settings()
    expected = [host(a.strip()) for a in settings.hdfs_datanodes.split(',') if a.strip()]
    fallback = HDFS(reachable=False, datanodes=[DataNode(host=h, state='down') for h in expected])
    try:
        async with asyncio.timeout(3):
            async with httpx.AsyncClient(timeout=3) as client:
                async def bean(name):
                    try:
                        response = await client.get(settings.hdfs_namenode_url.rstrip('/') + '/jmx',
                                                    params={'qry': 'Hadoop:service=NameNode,name=' + name})
                        response.raise_for_status()
                        return response.json()['beans'][0]
                    except Exception:
                        return None
                info, state, fs = await asyncio.gather(*(bean(n) for n in (
                    'NameNodeInfo', 'FSNamesystemState', 'FSNamesystem')))
                if info is None:
                    return fallback
                live = info['LiveNodes']
                live = json.loads(live) if isinstance(live, str) else live
                nodes = []
                for h in expected:
                    item = next((v for k, v in live.items() if h in {
                        host(k), host(v.get('infoAddr', '')), host(v.get('xferaddr', ''))}), None)
                    nodes.append(DataNode(host=h, state='up' if item is not None else 'down',
                                          used_bytes=item.get('usedSpace', item.get('used')) if item else None,
                                          capacity_bytes=item.get('capacity') if item else None))
                counts = {**(fs or {}), **(state or {})}
                return HDFS(reachable=True, namenode=NameNode(
                    state=counts.get('FSState', (fs or {}).get('tag.HAState', 'reachable')),
                    used_bytes=info.get('Used', counts.get('CapacityUsed')),
                    capacity_bytes=info.get('Total', counts.get('CapacityTotal')),
                    files=counts.get('FilesTotal'), blocks=counts.get('BlocksTotal', info.get('TotalBlocks'))),
                    datanodes=nodes)
    except Exception:
        return fallback
