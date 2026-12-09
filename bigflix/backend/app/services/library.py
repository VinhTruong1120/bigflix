from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from app.models.events import WatchEvent
from app.models.library import Rating, Reaction, WatchlistItem
from app.models.movies import Movie
from app.schemas.library import HistoryItem, MyState
from app.services.movies import _outputs


def _require_movie(session: Session, movie_id: int) -> None:
    if session.get(Movie, movie_id) is None:
        raise HTTPException(404, 'Movie not found')


def my_state(session: Session, user_id: int, movie_id: int) -> MyState:
    _require_movie(session, movie_id)
    rating = session.get(Rating, (user_id, movie_id))
    reaction = session.get(Reaction, (user_id, movie_id))
    return MyState(rating=rating.stars if rating else None,
                   reaction=reaction.kind if reaction else None,
                   in_watchlist=session.get(WatchlistItem, (user_id, movie_id)) is not None)


def set_rating(session: Session, user_id: int, movie_id: int, stars: int) -> MyState:
    _require_movie(session, movie_id)
    row = session.get(Rating, (user_id, movie_id))
    if row is None:
        session.add(Rating(user_id=user_id, movie_id=movie_id, stars=stars))
    else:
        row.stars = stars
        row.updated_at = func.now()
    session.commit()
    return my_state(session, user_id, movie_id)


def set_reaction(session: Session, user_id: int, movie_id: int, kind: str) -> MyState:
    _require_movie(session, movie_id)
    row = session.get(Reaction, (user_id, movie_id))
    if row is None:
        session.add(Reaction(user_id=user_id, movie_id=movie_id, kind=kind))
    else:
        row.kind = kind
        row.updated_at = func.now()
    session.commit()
    return my_state(session, user_id, movie_id)


def clear(session: Session, model, user_id: int, movie_id: int) -> MyState:
    _require_movie(session, movie_id)
    session.execute(delete(model).where(model.user_id == user_id, model.movie_id == movie_id))
    session.commit()
    return my_state(session, user_id, movie_id)


def add_watchlist(session: Session, user_id: int, movie_id: int) -> MyState:
    _require_movie(session, movie_id)
    if session.get(WatchlistItem, (user_id, movie_id)) is None:
        session.add(WatchlistItem(user_id=user_id, movie_id=movie_id))
        session.commit()
    return my_state(session, user_id, movie_id)


def list_watchlist(session: Session, user_id: int):
    rows = session.scalars(select(Movie).join(WatchlistItem, WatchlistItem.movie_id == Movie.id)
                           .where(WatchlistItem.user_id == user_id)
                           .order_by(WatchlistItem.added_at.desc(), Movie.id)).all()
    return _outputs(session, list(rows))


def list_history(session: Session, user_id: int, limit: int = 100) -> list[HistoryItem]:
    stats = session.execute(
        select(WatchEvent.movie_id, func.max(WatchEvent.ts), func.count())
        .where(WatchEvent.user_id == user_id, WatchEvent.action == 'view')
        .group_by(WatchEvent.movie_id).order_by(func.max(WatchEvent.ts).desc()).limit(limit)).all()
    movies = {m.id: m for m in _outputs(session, list(session.scalars(
        select(Movie).where(Movie.id.in_([s[0] for s in stats])))))}
    return [HistoryItem(movie=movies[movie_id], last_viewed_at=last, views=count)
            for movie_id, last, count in stats if movie_id in movies]


def remove_history(session: Session, user_id: int, movie_id: int) -> None:
    session.execute(delete(WatchEvent).where(WatchEvent.user_id == user_id,
                                             WatchEvent.movie_id == movie_id,
                                             WatchEvent.action == 'view'))
    session.commit()
