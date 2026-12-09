from datetime import datetime, timezone
from sqlalchemy import select
from app.models.events import WatchEvent
from app.models.library import Rating, Reaction
from app.models.movies import SimilarItem
from sqlalchemy.dialects.postgresql import insert
from app.models.movies import Movie
from app.models.recommendations import UserRecommendation
from app.models.users import User


def get(session, user_id):
    return session.get(UserRecommendation, user_id)


def popular(session):
    return list(session.scalars(select(Movie).order_by(
        Movie.poster_path.is_(None), Movie.n_ratings.desc(), Movie.avg_rating.desc(), Movie.id).limit(10)))


def ordered_movies(session, ids):
    rows = {row.id: row for row in session.scalars(select(Movie).where(Movie.id.in_(ids)))}
    return [rows[id] for id in dict.fromkeys(ids) if id in rows]


def upsert(session, user_id, payload):
    if session.get(User, user_id) is None:
        return False
    values = dict(user_id=user_id, movie_ids=payload.movie_ids,
                  top_genres=payload.top_genres, source_ts=datetime.fromtimestamp(
                      payload.source_ts / 1000, timezone.utc), updated_at=datetime.now(timezone.utc))
    statement = insert(UserRecommendation).values(**values)
    session.execute(statement.on_conflict_do_update(
        index_elements=['user_id'], set_={key: value for key, value in values.items() if key != 'user_id'}))
    session.commit()
    session.expire_all()
    return True


def behaviour(session, user_id):
    """Everything the user has done: viewed movie ids, {movie: stars}, {movie: 'like'|'dislike'}."""
    viewed = set(session.scalars(select(WatchEvent.movie_id).where(
        WatchEvent.user_id == user_id, WatchEvent.action.in_(('view', 'detail'))).distinct()))
    ratings = dict(session.execute(select(Rating.movie_id, Rating.stars).where(Rating.user_id == user_id)).all())
    reactions = dict(session.execute(select(Reaction.movie_id, Reaction.kind).where(Reaction.user_id == user_id)).all())
    return viewed, ratings, reactions


def candidates(session, exclude, limit=600):
    statement = select(Movie).order_by(Movie.poster_path.is_(None), Movie.n_ratings.desc(), Movie.avg_rating.desc(), Movie.id)
    if exclude:
        statement = statement.where(Movie.id.not_in(exclude))
    return list(session.scalars(statement.limit(limit)))


def similar_scores(session, movie_ids):
    if not movie_ids:
        return []
    return list(session.execute(select(SimilarItem.movie_id, SimilarItem.similar_movie_id, SimilarItem.score)
                                .where(SimilarItem.movie_id.in_(movie_ids))).all())
