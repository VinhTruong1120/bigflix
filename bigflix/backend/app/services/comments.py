from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.comments import Comment
from app.models.library import Rating, Reaction
from app.models.movies import Movie
from app.models.users import User
from app.schemas.comments import CommentOut, CommentPage


def _out(comment: Comment, username: str, viewer_id: int, rating: int | None = None,
         reaction: str | None = None) -> CommentOut:
    return CommentOut(id=comment.id, user_id=comment.user_id, username=username, body=comment.body,
                      created_at=comment.created_at, mine=comment.user_id == viewer_id,
                      rating=rating, reaction=reaction)


def _require_movie(session: Session, movie_id: int) -> None:
    if session.get(Movie, movie_id) is None:
        raise HTTPException(404, 'Movie not found')


def list_comments(session: Session, movie_id: int, viewer_id: int, limit: int, offset: int) -> CommentPage:
    _require_movie(session, movie_id)
    total = session.scalar(select(func.count()).select_from(Comment).where(Comment.movie_id == movie_id))
    rows = session.execute(select(Comment, User.username, Rating.stars, Reaction.kind)
                           .join(User, User.id == Comment.user_id)
                           .outerjoin(Rating, (Rating.user_id == Comment.user_id) & (Rating.movie_id == Comment.movie_id))
                           .outerjoin(Reaction, (Reaction.user_id == Comment.user_id) & (Reaction.movie_id == Comment.movie_id))
                           .where(Comment.movie_id == movie_id)
                           .order_by(Comment.created_at.desc(), Comment.id.desc())
                           .limit(limit).offset(offset)).all()
    return CommentPage(items=[_out(c, name, viewer_id, stars, kind) for c, name, stars, kind in rows], total=total)


def add_comment(session: Session, movie_id: int, user: User, body: str) -> CommentOut:
    _require_movie(session, movie_id)
    comment = Comment(movie_id=movie_id, user_id=user.id, body=body)
    session.add(comment)
    session.commit()
    session.refresh(comment)
    rating = session.get(Rating, (user.id, movie_id))
    reaction = session.get(Reaction, (user.id, movie_id))
    return _out(comment, user.username, user.id, rating.stars if rating else None,
                reaction.kind if reaction else None)


def delete_comment(session: Session, comment_id: int, user: User) -> int:
    comment = session.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(404, 'Comment not found')
    if comment.user_id != user.id and not user.is_admin:
        raise HTTPException(403, 'Chỉ chủ bình luận hoặc quản trị viên mới được xóa')
    session.delete(comment)
    session.commit()
    return comment_id
