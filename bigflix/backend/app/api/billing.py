from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.schemas.billing import CheckoutIn, PaymentOut, Plan, SubscriptionOut
from app.services import billing

router = APIRouter(prefix='/billing', tags=['billing'])


@router.get('/plans', response_model=list[Plan])
def plans():
    return list(billing.PLANS.values())


@router.get('/subscription', response_model=SubscriptionOut)
def subscription(user=Depends(get_current_user), session: Session = Depends(get_session)):
    return billing.subscription_out(session, user.id)


@router.post('/checkout', response_model=PaymentOut, status_code=201,
             responses={402: {'description': 'Card declined'}})
def checkout(body: CheckoutIn, user=Depends(get_current_user), session: Session = Depends(get_session)):
    return billing.checkout(session, user.id, body)


@router.post('/cancel', response_model=SubscriptionOut)
def cancel(user=Depends(get_current_user), session: Session = Depends(get_session)):
    billing.cancel(session, user.id)
    return billing.subscription_out(session, user.id)


@router.get('/payments', response_model=list[PaymentOut])
def payments(user=Depends(get_current_user), session: Session = Depends(get_session)):
    return billing.list_payments(session, user.id)
