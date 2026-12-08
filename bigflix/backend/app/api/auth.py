from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import get_current_user
from app.models.users import User
from app.schemas.auth import RegisterIn, LoginIn, UserOut, Me, Token
from app.services import auth

router = APIRouter(tags=['auth'])


@router.post('/auth/register', response_model=UserOut, status_code=201, responses={409: {'description': 'Duplicate username'}})
def register(body: RegisterIn, session: Session = Depends(get_session)):
    return auth.register(session, body)


@router.post('/auth/login', response_model=Token, responses={401: {'description': 'Invalid credentials'}})
def login(body: LoginIn, session: Session = Depends(get_session)):
    return auth.login(session, body)


@router.get('/me', response_model=Me)
def me(user: User = Depends(get_current_user)):
    return Me(id=user.id, username=user.username, is_admin=user.is_admin)
