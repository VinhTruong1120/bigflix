import re

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.models.library import Rating, Reaction, WatchlistItem
from app.models.movies import Movie as MovieRow
from app.schemas.billing import PlayOut, Stream, Trailer
from app.schemas.events import EventIn
from app.schemas.library import HistoryItem, MyState, RatingIn, ReactionIn
from app.schemas.movies import Movie
from app.services import billing, library, tmdb
from app.services.events import record, record_action
from app.services.hub import hub
from app.services.movies import brief_movie, get_movie

router = APIRouter(tags=['library'])
NOT_FOUND = {404: {'description': 'Movie not found'}}


@router.get('/movies/{id}/me', response_model=MyState, responses=NOT_FOUND)
def my_state(id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.my_state(session, user.id, id)


@router.put('/movies/{id}/rating', response_model=MyState, responses=NOT_FOUND)
async def put_rating(id: int, body: RatingIn, request: Request, user=Depends(get_current_user),
                     session: Session = Depends(get_session)):
    state = library.set_rating(session, user.id, id, body.stars)
    await record_action(session, user.id, brief_movie(session, id), 'rate', request.app.state.producer, hub,
                        float(body.stars))
    return state


@router.delete('/movies/{id}/rating', response_model=MyState, responses=NOT_FOUND)
def delete_rating(id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.clear(session, Rating, user.id, id)


@router.put('/movies/{id}/reaction', response_model=MyState, responses=NOT_FOUND)
async def put_reaction(id: int, body: ReactionIn, request: Request, user=Depends(get_current_user),
                       session: Session = Depends(get_session)):
    state = library.set_reaction(session, user.id, id, body.kind)
    await record_action(session, user.id, brief_movie(session, id), body.kind, request.app.state.producer, hub)
    return state


@router.delete('/movies/{id}/reaction', response_model=MyState, responses=NOT_FOUND)
def delete_reaction(id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.clear(session, Reaction, user.id, id)


@router.get('/watchlist', response_model=list[Movie])
def watchlist(user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.list_watchlist(session, user.id)


@router.put('/watchlist/{movie_id}', response_model=MyState, responses=NOT_FOUND)
def add_watchlist(movie_id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.add_watchlist(session, user.id, movie_id)


@router.delete('/watchlist/{movie_id}', response_model=MyState, responses=NOT_FOUND)
def remove_watchlist(movie_id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.clear(session, WatchlistItem, user.id, movie_id)


@router.get('/history', response_model=list[HistoryItem])
def history(user=Depends(get_current_user), session: Session = Depends(get_session)):
    return library.list_history(session, user.id)


@router.delete('/history/{movie_id}', response_model=list[HistoryItem])
def delete_history(movie_id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    library.remove_history(session, user.id, movie_id)
    return library.list_history(session, user.id)


@router.post('/movies/{id}/play', response_model=PlayOut,
             responses={**NOT_FOUND, 402: {'description': 'Free monthly plays used up'}})
async def play(id: int, request: Request, user=Depends(get_current_user), session: Session = Depends(get_session)):
    movie = get_movie(session, id)
    row = session.get(MovieRow, id)
    stream = free_stream(row)
    if stream is None:  # freely licensed films are always watchable; others follow the plan quota
        billing.check_can_play(session, user.id, id)
    accepted = await record(session, user.id, EventIn(movie_id=id, action='view'), request.app.state.producer, hub)
    trailer = None if stream else tmdb.fetch_trailer(movie.tmdb_id)
    return PlayOut(event_id=accepted['event_id'], trailer=Trailer(**trailer) if trailer else None, stream=stream,
                   subscription=billing.subscription_out(session, user.id))


_ARCHIVE_ID = re.compile(r'^[A-Za-z0-9._-]{1,200}$')


def free_stream(row) -> Stream | None:
    if row is None or not row.stream_id or not _ARCHIVE_ID.fullmatch(row.stream_id):
        return None
    return Stream(embed_url=f'https://archive.org/embed/{row.stream_id}',
                  source_url=f'https://archive.org/details/{row.stream_id}',
                  license=row.stream_license or '', credit=row.stream_credit or '')
