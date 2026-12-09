from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.billing import Payment, Subscription
from app.models.comments import Comment
from app.models.events import WatchEvent
from app.models.library import Rating, Reaction, WatchlistItem
from app.models.movies import Genre, Movie, MovieGenre
from app.models.users import User
from app.schemas.ops import DayCount, Engagement, EngagementTotals, GenreViews, PlanCount, TopMovie


def summary(session: Session, days: int = 14, top: int = 8) -> Engagement:
    now = datetime.now(timezone.utc)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=days - 1)
    week = now - timedelta(days=7)
    one = lambda statement: session.scalar(statement) or 0
    views = WatchEvent.action == 'view'
    day = func.date_trunc('day', WatchEvent.ts)
    by_day = dict(session.execute(select(day, func.count()).where(views, WatchEvent.ts >= start).group_by(day)).all())
    top_movies = session.execute(
        select(Movie.id, Movie.title, func.count().label('n')).select_from(WatchEvent).join(Movie, Movie.id == WatchEvent.movie_id)
        .where(views, WatchEvent.ts >= week).group_by(Movie.id, Movie.title)
        .order_by(func.count().desc(), Movie.id).limit(top)).all()
    top_genres = session.execute(
        select(Genre.name, func.count().label('n')).select_from(WatchEvent)
        .join(MovieGenre, MovieGenre.movie_id == WatchEvent.movie_id).join(Genre, Genre.id == MovieGenre.genre_id)
        .where(views, WatchEvent.ts >= week).group_by(Genre.name).order_by(func.count().desc(), Genre.name).limit(top)).all()
    plans = session.execute(select(Subscription.plan, func.count()).where(Subscription.expires_at > now)
                            .group_by(Subscription.plan).order_by(Subscription.plan)).all()
    paid = Payment.status == 'succeeded'
    totals = EngagementTotals(
        users=one(select(func.count()).select_from(User)),
        views=one(select(func.count()).select_from(WatchEvent).where(views)),
        ratings=one(select(func.count()).select_from(Rating)),
        avg_stars=round(session.scalar(select(func.avg(Rating.stars))) or 0, 2),
        likes=one(select(func.count()).select_from(Reaction).where(Reaction.kind == 'like')),
        dislikes=one(select(func.count()).select_from(Reaction).where(Reaction.kind == 'dislike')),
        comments=one(select(func.count()).select_from(Comment)),
        watchlist=one(select(func.count()).select_from(WatchlistItem)),
        payments=one(select(func.count()).select_from(Payment).where(paid)),
        revenue_vnd=one(select(func.sum(Payment.amount_vnd)).where(paid)))
    return Engagement(
        totals=totals,
        views_per_day=[DayCount(day=(start + timedelta(days=i)).date(), count=by_day.get(start + timedelta(days=i), 0))
                       for i in range(days)],
        top_movies=[TopMovie(id=i, title=t, views=n) for i, t, n in top_movies],
        top_genres=[GenreViews(genre=g, views=n) for g, n in top_genres],
        plans=[PlanCount(plan=p, users=n) for p, n in plans])
