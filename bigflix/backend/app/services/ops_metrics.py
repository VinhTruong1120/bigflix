from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.events import WatchEvent
from app.models.metrics import PipelineMetric
from app.models.movies import Genre, Movie, MovieGenre
from app.schemas.ops import ALS, EventMetrics, GenreDistribution, Metrics, MinuteCount


def summary(session: Session) -> Metrics:
    metric = session.get(PipelineMetric, 'als')
    if metric is None:
        raise HTTPException(503, 'ALS metrics not seeded')
    now = datetime.now(timezone.utc)
    end = now.replace(second=0, microsecond=0)
    start = end - timedelta(minutes=59)
    minute = func.date_trunc('minute', WatchEvent.ts)
    counts = dict(session.execute(
        select(minute, func.count()).where(WatchEvent.ts >= start, WatchEvent.ts <= now)
        .group_by(minute)
    ).all())
    distribution = session.execute(
        select(Genre.name, func.sum(Movie.n_ratings))
        .select_from(Genre).join(MovieGenre, Genre.id == MovieGenre.genre_id)
        .join(Movie, Movie.id == MovieGenre.movie_id)
        .group_by(Genre.name).order_by(Genre.name)
    ).all()
    return Metrics(
        als=ALS.model_validate(metric.value),
        events=EventMetrics(
            total=session.scalar(select(func.count()).select_from(WatchEvent)),
            per_minute=[MinuteCount(ts=ts, count=counts.get(ts, 0))
                        for ts in (start + timedelta(minutes=i) for i in range(60))],
        ),
        genre_distribution=[GenreDistribution(genre=g, count=c) for g, c in distribution],
    )
