from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db import get_session
from app.schemas.movies import Movie, MoviePage, GenreCount
from app.services import movies as service

router = APIRouter(tags=['movies'])


@router.get('/movies', response_model=MoviePage)
def movies(genre: str | None = None, q: str | None = None,
           sort: Literal['popular', 'rating', 'year'] = 'popular',
           limit: int = Query(24, ge=1), offset: int = Query(0, ge=0),
           session: Session = Depends(get_session)):
    return service.list_movies(session, genre, q, sort, limit, offset)


@router.get('/movies/{id}', response_model=Movie, responses={404: {'description': 'Movie not found'}})
def movie(id: int, session: Session = Depends(get_session)):
    return service.get_movie(session, id)


@router.get('/genres', response_model=list[GenreCount])
def genres(session: Session = Depends(get_session)):
    return service.list_genres(session)
