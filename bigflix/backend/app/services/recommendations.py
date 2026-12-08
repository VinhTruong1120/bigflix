import logging
import re
import math
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from app.repositories import recommendations
from app.schemas.recommendations import Recs, TopGenre
from app.services.movies import _outputs

logger = logging.getLogger(__name__)


class Message(BaseModel):
    model_config = ConfigDict(strict=True)
    user_id: str
    ts: int = Field(ge=0, le=253402300799999)
    source_ts: int = Field(ge=0, le=253402300799999)
    movie_ids: list[int] = Field(max_length=10)
    top_genres: list[list]


def get_recs(session, user_id) -> Recs:
    row = recommendations.get(session, user_id)
    if row is None:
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
