from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.schemas.comments import CommentIn, CommentOut, CommentPage, Deleted
from app.services import comments

router = APIRouter(tags=['comments'])


@router.get('/movies/{id}/comments', response_model=CommentPage, responses={404: {'description': 'Movie not found'}})
def list_comments(id: int, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                  user=Depends(get_current_user), session: Session = Depends(get_session)):
    return comments.list_comments(session, id, user.id, limit, offset)


@router.post('/movies/{id}/comments', response_model=CommentOut, status_code=201,
             responses={404: {'description': 'Movie not found'}})
def add_comment(id: int, body: CommentIn, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return comments.add_comment(session, id, user, body.body)


@router.delete('/comments/{comment_id}', response_model=Deleted,
               responses={403: {'description': 'Not the author'}, 404: {'description': 'Comment not found'}})
def delete_comment(comment_id: int, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return Deleted(id=comments.delete_comment(session, comment_id, user))
