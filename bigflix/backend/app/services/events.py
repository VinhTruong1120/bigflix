import logging
from datetime import datetime, timezone
from app.repositories import events
from app.services.movies import get_movie
from app.services.pipeline import pipeline

logger = logging.getLogger(__name__)


async def record(session, user_id, body, producer, hub):
    return await record_action(session, user_id, get_movie(session, body.movie_id), body.action, producer, hub)


async def record_action(session, user_id, movie, action, producer, hub, value=None):
    """Persist one behaviour event and publish it to Kafka topic movie-events (consumed by Spark)."""
    ts = int(datetime.now(timezone.utc).timestamp() * 1000)
    row = events.save(session, user_id, movie.id, action,
                      datetime.fromtimestamp(ts / 1000, timezone.utc), value)
    payload = dict(ts=ts, user_id=f'u{user_id}', movie_id=movie.id,
                   action=action, genres=movie.genres)
    if value is not None:
        payload['value'] = value
    partition = offset = None
    try:
        partition, offset = await producer.send(user_id, payload)
    except Exception:
        logger.warning('Kafka event delivery unavailable; event retained in database')
    else:
        events.delivery(session, row, partition, offset)
    hub.publish('ops-events', dict(ts=ts, user_id=user_id, movie_id=movie.id,
                                  title=movie.title, partition=partition, offset=offset))
    pipeline.publish('watch', dict(ts=ts, user_id=f'u{user_id}', movie_id=movie.id,
                                   title=movie.title, partition=partition, offset=offset))
    return {'event_id': row.id}
