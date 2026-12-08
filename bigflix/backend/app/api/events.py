from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.schemas.events import EventIn, EventAccepted
from app.services.events import record
from app.services.hub import hub

router = APIRouter(tags=['events'])


@router.post('/events', response_model=EventAccepted, status_code=202, responses={404: {'description': 'Movie not found'}})
async def events(body: EventIn, request: Request, user=Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return await record(session, user.id, body, request.app.state.producer, hub)
