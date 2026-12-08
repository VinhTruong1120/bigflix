import asyncio
import time
from urllib.parse import quote

import httpx
from app.config import get_settings
from app.schemas.ops import Spark, SparkApp, Worker, Executor


async def status() -> Spark:
    result = Spark(reachable=False, status='unreachable', workers=[], apps=[])
    settings = get_settings()
    try:
        async with asyncio.timeout(3):
            async with httpx.AsyncClient(timeout=3) as client:
                async def master():
                    try:
                        response = await client.get(settings.spark_master_url.rstrip('/') + '/json/')
                        response.raise_for_status()
                        data = response.json()
                        parsed = Spark(reachable=True, status=data['status'],
                            workers=[Worker(host=w['host'], state=w['state'], cores=w['cores'], memory_mb=w['memory']) for w in data['workers']],
                            apps=[SparkApp(name=a['name'], state=a['state'], cores=a['cores']) for a in data['activeapps']])
                        result.reachable, result.status = parsed.reachable, parsed.status
                        result.workers, result.apps = parsed.workers, parsed.apps
                    except Exception:
                        pass
                async def driver():
                    try:
                        base = settings.spark_driver_url.rstrip('/') + '/api/v1/applications'
                        response = await client.get(base)
                        response.raise_for_status()
                        apps = response.json()
                        running = next((a for a in apps if a['attempts'] and not a['attempts'][0]['completed']), None)
                        result.driver_reachable = True
                        if running is None:
                            return
                        result.app_uptime_s = max(0, time.time() - running['attempts'][0]['startTimeEpoch'] / 1000)
                        response = await client.get(base + '/' + quote(running['id'], safe='') + '/executors')
                        response.raise_for_status()
                        result.executors = [Executor(id=e['id'], host=e['hostPort'].rsplit(':', 1)[0],
                            active_tasks=e['activeTasks'], completed_tasks=e['completedTasks'],
                            memory_used_mb=e['memoryUsed'] / 1048576, memory_total_mb=e['maxMemory'] / 1048576,
                            gc_ms=e['totalGCTime']) for e in response.json() if e['id'] != 'driver']
                    except Exception:
                        pass
                await asyncio.gather(master(), driver())
    except Exception:
        pass
    return result
