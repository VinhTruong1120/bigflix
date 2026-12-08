from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.api import api_router
from app.config import get_settings
from app.db import check_database

import asyncio
from contextlib import asynccontextmanager
from app.db import SessionLocal
from app.kafka_io import EventProducer, RecommendationConsumer, StreamMetricsConsumer
from app.services.hub import hub
from app.services.pipeline import pipeline
from app.services.recommendations import handle_message
from app.services import ops_offsets


@asynccontextmanager
async def lifespan(app):
    producer = EventProducer()
    app.state.producer = producer

    async def receive(data):
        with SessionLocal() as session:
            await handle_message(data, session, hub)

    await producer.start()
    consumer_task = asyncio.create_task(RecommendationConsumer().run(receive))
    metrics_task = asyncio.create_task(StreamMetricsConsumer().run())
    pipeline.start()
    try:
        yield
    finally:
        metrics_task.cancel()
        await asyncio.gather(metrics_task, return_exceptions=True)
        await pipeline.stop()
        consumer_task.cancel()
        await asyncio.gather(consumer_task, return_exceptions=True)
        await producer.stop()
        await ops_offsets.close()


app = FastAPI(title='BigFlix', version='0.1.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(','),
                   allow_methods=['*'], allow_headers=['*'])
app.include_router(api_router)


class Health(BaseModel):
    status: str
    db: bool


@app.get('/api/health', response_model=Health, tags=['health'])
def health():
    return Health(status='ok', db=check_database())
