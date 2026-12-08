import asyncio
import json


class Hub:
    def __init__(self):
        self.subscribers = {}

    def subscribe(self, user_id: int | str) -> asyncio.Queue:
        queue = asyncio.Queue(maxsize=100)
        self.subscribers.setdefault(user_id, set()).add(queue)
        return queue

    def unsubscribe(self, user_id, queue):
        queues = self.subscribers.get(user_id)
        if queues is not None:
            queues.discard(queue)
            if not queues:
                self.subscribers.pop(user_id, None)

    def publish(self, user_id, data: dict):
        for queue in tuple(self.subscribers.get(user_id, ())):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(data)


hub = Hub()


async def event_stream(hub, topic, event):
    queue = hub.subscribe(topic)
    try:
        while True:
            try:
                data = await asyncio.wait_for(queue.get(), timeout=15)
                yield f'event: {event}\ndata: {json.dumps(data)}\n\n'
            except TimeoutError:
                yield ': keepalive\n\n'
    finally:
        hub.unsubscribe(topic, queue)
