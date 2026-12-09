import logging
import re
import math
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from app.repositories import recommendations
from app.schemas.recommendations import Recs, TopGenre
from app.repositories import movies as movie_repo
from app.services.movies import _outputs

logger = logging.getLogger(__name__)


class Message(BaseModel):
    model_config = ConfigDict(strict=True)
    user_id: str
    ts: int = Field(ge=0, le=253402300799999)
    source_ts: int = Field(ge=0, le=253402300799999)
    movie_ids: list[int] = Field(max_length=10)
    top_genres: list[list]


WEIGHTS = {'view': 1.0, 'like': 2.0, 'dislike': -1.5}


def _weights(viewed, ratings, reactions) -> dict[int, float]:
    """Per-movie interest, using the same gains as the Spark stream (recommender_core.event_gain)."""
    weight: dict[int, float] = {}
    for movie_id in viewed:
        weight[movie_id] = weight.get(movie_id, 0.0) + WEIGHTS['view']
    for movie_id, stars in ratings.items():
        weight[movie_id] = weight.get(movie_id, 0.0) + (stars - 3) * 0.7
    for movie_id, kind in reactions.items():
        weight[movie_id] = weight.get(movie_id, 0.0) + WEIGHTS[kind]
    return weight


def personalized(session, user_id, k=10) -> Recs | None:
    """Fallback when the stream has no row for the user: genre affinity + similar movies from own behaviour."""
    viewed, ratings, reactions = recommendations.behaviour(session, user_id)
    weight = _weights(viewed, ratings, reactions)
    if not any(w > 0 for w in weight.values()):
        return None
    genres_of = movie_repo.genres_for_movies(session, list(weight))
    affinity: dict[str, float] = {}
    for movie_id, w in weight.items():
        for genre in genres_of.get(movie_id, []):
            affinity[genre] = affinity.get(genre, 0.0) + w
    boost: dict[int, float] = {}
    for source, target, score in recommendations.similar_scores(session, [m for m, w in weight.items() if w > 0]):
        boost[target] = boost.get(target, 0.0) + 0.5 * score * weight[source]
    pool = recommendations.candidates(session, set(weight))
    pool_genres = movie_repo.genres_for_movies(session, [m.id for m in pool])
    ranked = sorted(pool, key=lambda m: (
        -(sum(affinity.get(g, 0.0) for g in pool_genres[m.id]) / math.sqrt(max(1, len(pool_genres[m.id])))
          + 0.05 * m.avg_rating + boost.get(m.id, 0.0)), -m.n_ratings, m.id))[:k]
    top = sorted(((g, s) for g, s in affinity.items() if s > 0), key=lambda x: (-x[1], x[0]))[:5]
    return Recs(items=_outputs(session, ranked), top_genres=[TopGenre(genre=g, score=round(s, 2)) for g, s in top],
                source='personalized', updated_at=None)


def get_recs(session, user_id) -> Recs:
    row = recommendations.get(session, user_id)
    if row is None:
        mine = personalized(session, user_id)
        if mine is not None:
            return mine
        return Recs(items=_outputs(session, recommendations.popular(session)),
                    top_genres=[], source='popular', updated_at=None)
    return Recs(items=_outputs(session, recommendations.ordered_movies(session, row.movie_ids)),
                top_genres=[TopGenre(genre=genre, score=score) for genre, score in row.top_genres],
                source='stream', updated_at=row.updated_at)


async def handle_message(data, session, hub):
    try:
        payload = Message.model_validate(data)
        if not re.fullmatch(r'u[1-9][0-9]*', payload.user_id):
            raise ValueError
        user_id = int(payload.user_id[1:])
        if user_id > 2147483647 or any(type(id) is not int or not -2147483648 <= id <= 2147483647 for id in payload.movie_ids):
            raise ValueError
        if any(len(pair) != 2 or not isinstance(pair[0], str)
               or type(pair[1]) not in (int, float) or not math.isfinite(pair[1])
               for pair in payload.top_genres):
            raise ValueError
        payload.top_genres = [[TopGenre(genre=genre, score=score).genre, float(score)]
                              for genre, score in payload.top_genres]
    except (ValidationError, ValueError, TypeError, OverflowError):
        logger.warning('Ignoring malformed recommendation message')
        return
    if recommendations.upsert(session, user_id, payload):
        hub.publish(user_id, get_recs(session, user_id).model_dump(mode='json'))
