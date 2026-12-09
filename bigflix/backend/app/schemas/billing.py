from datetime import datetime
from pydantic import BaseModel, Field


class Plan(BaseModel):
    id: str
    name: str
    price_vnd: int
    monthly_plays: int | None  # None = unlimited
    features: list[str]


class SubscriptionOut(BaseModel):
    plan: str
    plan_name: str
    expires_at: datetime | None
    plays_used: int
    plays_limit: int | None


class CheckoutIn(BaseModel):
    plan: str
    card_number: str = Field(min_length=12, max_length=23)
    exp: str = Field(pattern=r'^(0[1-9]|1[0-2])/\d{2}$')
    cvc: str = Field(pattern=r'^\d{3,4}$')


class PaymentOut(BaseModel):
    id: int
    plan: str
    amount_vnd: int
    status: str
    card_last4: str
    created_at: datetime


class Trailer(BaseModel):
    key: str
    name: str


class Stream(BaseModel):
    embed_url: str
    source_url: str
    license: str
    credit: str


class PlayOut(BaseModel):
    event_id: int
    trailer: Trailer | None
    stream: Stream | None = None
    subscription: SubscriptionOut
