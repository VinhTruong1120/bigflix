from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from app.models.movies import Movie
from app.models.recommendations import UserRecommendation
from app.models.users import User


def get(session, user_id):
    return session.get(UserRecommendation, user_id)


def popular(session):
    return list(session.scalars(select(Movie).order_by(
        Movie.n_ratings.desc(), Movie.avg_rating.desc(), Movie.id).limit(10)))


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
