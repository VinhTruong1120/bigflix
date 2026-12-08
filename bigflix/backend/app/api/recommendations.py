from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.schemas.recommendations import Recs
from app.services.recommendations import get_recs
from app.services.hub import hub, event_stream

router = APIRouter(tags=['recommendations'])


@router.get('/recommendations', response_model=Recs)
def recommendations(user=Depends(get_current_user), session: Session = Depends(get_session)):
    return get_recs(session, user.id)


@router.get('/recommendations/stream', response_model=Recs, response_class=StreamingResponse,
            responses={200: {'content': {'text/event-stream': {'schema': {'$ref': '#/components/schemas/Recs'}}},
                             'description': 'SSE event recommendations; data is Recs'}})
async def stream(user=Depends(get_current_user)):
    return StreamingResponse(event_stream(hub, user.id, 'recommendations'),
                             media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})
