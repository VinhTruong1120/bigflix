from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from app.deps import require_admin
from app.schemas.events import Watch
from app.services.hub import hub, event_stream
from app.schemas.pipeline import Batches, LatencySummary
from app.services.pipeline import pipeline, pipeline_stream

router = APIRouter(tags=['ops'])


@router.get('/ops/events/stream', response_model=Watch, response_class=StreamingResponse,
            responses={200: {'content': {'text/event-stream': {'schema': {'$ref': '#/components/schemas/Watch'}}},
                             'description': 'Admin SSE event watch; data is Watch'}})
async def stream(user=Depends(require_admin)):
    return StreamingResponse(event_stream(hub, 'ops-events', 'watch'),
                             media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@router.get('/ops/pipeline/stream', response_class=StreamingResponse,
            responses={200: {'content': {'text/event-stream': {'schema': {'type': 'string'}}},
                             'description': 'Admin SSE; events watch, rec, batch and health (JSON data)'}})
async def pipeline_events(user=Depends(require_admin)):
    return StreamingResponse(pipeline_stream(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@router.get('/ops/stream/batches', response_model=Batches)
async def batches(limit: int = Query(60, ge=1, le=200), user=Depends(require_admin)):
    return pipeline.batches(limit)


@router.get('/ops/latency', response_model=LatencySummary)
async def latency(user=Depends(require_admin)):
    return pipeline.latency_summary()
