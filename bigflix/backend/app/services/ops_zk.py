import asyncio

from app.config import get_settings
from app.schemas.ops import Zookeeper, ZookeeperNode


async def _node(address: str) -> ZookeeperNode:
    host, port = address.rsplit(':', 1) if ':' in address else (address, '2181')
    down = ZookeeperNode(host=host, mode='unreachable', connections=0, avg_latency_ms=0)
    writer = None
    deadline = asyncio.get_running_loop().time() + 3
    try:
        async with asyncio.timeout(3):
            try:
                reader, writer = await asyncio.open_connection(host, int(port))
                writer.write(b'mntr')
                await writer.drain()
                raw = await reader.read(65536)
                # mntr is small, but TCP can split its response across reads.
                while chunk := await reader.read(65536):
                    raw += chunk
                    if len(raw) > 262144:
                        raise ValueError('mntr response too large')
                fields = dict(line.split(None, 1) for line in raw.decode().splitlines() if len(line.split(None, 1)) == 2)
                return ZookeeperNode(
                    host=host, mode=fields['zk_server_state'],
                    connections=int(fields['zk_num_alive_connections']),
                    avg_latency_ms=float(fields['zk_avg_latency']),
                )
            finally:
                if writer is not None:
                    writer.close()
                    await asyncio.wait_for(
                        writer.wait_closed(),
                        timeout=max(0.001, deadline - asyncio.get_running_loop().time()),
                    )
    except Exception:
        return down


async def status() -> Zookeeper:
    addresses = get_settings().zk_hosts.split('/', 1)[0]
    nodes = await asyncio.gather(*(_node(a.strip()) for a in addresses.split(',') if a.strip()))
    return Zookeeper(reachable=any(n.mode != 'unreachable' for n in nodes), nodes=nodes)
