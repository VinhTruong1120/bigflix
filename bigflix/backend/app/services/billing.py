"""Simulated subscription billing. No real payment provider is contacted and no card data is stored."""
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.billing import Payment, Subscription
from app.models.events import WatchEvent
from app.models.movies import Movie
from app.schemas.billing import CheckoutIn, Plan, PaymentOut, SubscriptionOut

FREE_MONTHLY_PLAYS = 5
SIMULATOR_CARD = '4242424242424242'  # accepted by the simulator; any other valid-looking card is declined
PLANS = {
    'free': Plan(id='free', name='Miễn phí', price_vnd=0, monthly_plays=FREE_MONTHLY_PLAYS,
                 features=[f'Xem {FREE_MONTHLY_PLAYS} phim mỗi tháng', 'Đề xuất cá nhân hóa', 'Đánh giá và danh sách xem sau']),
    'standard': Plan(id='standard', name='Tiêu chuẩn', price_vnd=49000, monthly_plays=None,
                     features=['Xem không giới hạn', 'Đề xuất cá nhân hóa', 'Đánh giá và danh sách xem sau']),
    'premium': Plan(id='premium', name='Cao cấp', price_vnd=99000, monthly_plays=None,
                    features=['Xem không giới hạn', 'Ưu tiên tính năng mới', 'Hỗ trợ ưu tiên']),
}


def now() -> datetime:
    return datetime.now(timezone.utc)


def month_start(moment: datetime) -> datetime:
    return moment.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def active_plan(session: Session, user_id: int) -> tuple[Plan, datetime | None]:
    sub = session.get(Subscription, user_id)
    if sub and sub.expires_at > now() and sub.plan in PLANS:
        return PLANS[sub.plan], sub.expires_at
    return PLANS['free'], None


def played_movie_ids(session: Session, user_id: int) -> set[int]:
    # Freely licensed films (stream_id set) never count against the monthly quota.
    return set(session.scalars(select(WatchEvent.movie_id).join(Movie, Movie.id == WatchEvent.movie_id).where(
        WatchEvent.user_id == user_id, WatchEvent.action == 'view', Movie.stream_id.is_(None),
        WatchEvent.ts >= month_start(now())).distinct()))


def subscription_out(session: Session, user_id: int) -> SubscriptionOut:
    plan, expires = active_plan(session, user_id)
    return SubscriptionOut(plan=plan.id, plan_name=plan.name, expires_at=expires,
                           plays_used=len(played_movie_ids(session, user_id)), plays_limit=plan.monthly_plays)


def check_can_play(session: Session, user_id: int, movie_id: int) -> None:
    plan, _ = active_plan(session, user_id)
    if plan.monthly_plays is None:
        return
    played = played_movie_ids(session, user_id)
    if movie_id not in played and len(played) >= plan.monthly_plays:
        raise HTTPException(402, f'Bạn đã dùng hết {plan.monthly_plays} lượt xem miễn phí trong tháng. '
                                 'Hãy nâng cấp gói để xem không giới hạn.')


def checkout(session: Session, user_id: int, body: CheckoutIn) -> PaymentOut:
    plan = PLANS.get(body.plan)
    if plan is None or plan.price_vnd == 0:
        raise HTTPException(422, 'Gói không hợp lệ')
    number = body.card_number.replace(' ', '').replace('-', '')
    if not (number.isdigit() and 12 <= len(number) <= 19):
        raise HTTPException(422, 'Số thẻ không hợp lệ')
    month, year = body.exp.split('/')
    expiry = datetime(2000 + int(year), int(month), 1, tzinfo=timezone.utc)
    if (expiry.year, expiry.month) < (now().year, now().month):
        raise HTTPException(422, 'Thẻ đã hết hạn')
    approved = number == SIMULATOR_CARD
    payment = Payment(user_id=user_id, plan=plan.id, amount_vnd=plan.price_vnd,
                      status='succeeded' if approved else 'declined', card_last4=number[-4:])
    session.add(payment)
    if approved:
        sub = session.get(Subscription, user_id)
        current = now()
        if sub and sub.plan == plan.id and sub.expires_at > current:
            sub.expires_at = sub.expires_at + timedelta(days=30)
        elif sub:
            sub.plan, sub.started_at, sub.expires_at = plan.id, current, current + timedelta(days=30)
        else:
            session.add(Subscription(user_id=user_id, plan=plan.id, started_at=current,
                                     expires_at=current + timedelta(days=30)))
    session.commit()
    session.refresh(payment)
    if not approved:
        raise HTTPException(402, 'Thẻ bị từ chối (chế độ giả lập chỉ chấp nhận thẻ test 4242 4242 4242 4242).')
    return PaymentOut.model_validate(payment, from_attributes=True)


def cancel(session: Session, user_id: int) -> None:
    sub = session.get(Subscription, user_id)
    if sub:
        session.delete(sub)
        session.commit()


def list_payments(session: Session, user_id: int) -> list[PaymentOut]:
    rows = session.scalars(select(Payment).where(Payment.user_id == user_id)
                           .order_by(Payment.created_at.desc(), Payment.id.desc())).all()
    return [PaymentOut.model_validate(r, from_attributes=True) for r in rows]
