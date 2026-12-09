from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from app.deps import get_current_user
from app.main import app
from app.models.billing import Payment, Subscription
from app.models.events import WatchEvent
from app.models.movies import Movie
from app.models.users import User


class FakeProducer:
    async def send(self, user_id, payload):
        return 0, 1


@pytest.fixture
def actor(api_client, monkeypatch):
    client, session = api_client
    user = User(username='p20-user', password_hash='unused')
    session.add(user)
    session.add_all([Movie(id=-8000 - i, title=f'P20 Movie {i}', avg_rating=5, n_ratings=1, tmdb_id=None)
                     for i in range(1, 9)])
    session.commit()
    app.dependency_overrides[get_current_user] = lambda: user
    app.state.producer = FakeProducer()
    monkeypatch.setattr('app.services.tmdb.fetch_trailer',
                        lambda tmdb_id, client=None: {'key': 'abcDEF12345', 'name': 'Official Trailer'})
    try:
        yield client, session, user
    finally:
        app.dependency_overrides.pop(get_current_user, None)


GOOD = {'plan': 'standard', 'card_number': '4242 4242 4242 4242', 'exp': '12/99', 'cvc': '123'}


def test_rating_upsert_and_clear(actor):
    client, _, _ = actor
    assert client.put('/api/movies/-8001/rating', json={'stars': 4}).json()['rating'] == 4
    assert client.put('/api/movies/-8001/rating', json={'stars': 2}).json()['rating'] == 2
    assert client.get('/api/movies/-8001/me').json() == {'rating': 2, 'reaction': None, 'in_watchlist': False}
    assert client.delete('/api/movies/-8001/rating').json()['rating'] is None
    assert client.put('/api/movies/-8001/rating', json={'stars': 6}).status_code == 422
    assert client.put('/api/movies/-9999/rating', json={'stars': 3}).status_code == 404


def test_reaction_switch_and_clear(actor):
    client, _, _ = actor
    assert client.put('/api/movies/-8001/reaction', json={'kind': 'like'}).json()['reaction'] == 'like'
    assert client.put('/api/movies/-8001/reaction', json={'kind': 'dislike'}).json()['reaction'] == 'dislike'
    assert client.delete('/api/movies/-8001/reaction').json()['reaction'] is None
    assert client.put('/api/movies/-8001/reaction', json={'kind': 'meh'}).status_code == 422


def test_watchlist_add_idempotent_list_remove(actor):
    client, _, _ = actor
    assert client.put('/api/watchlist/-8001').json()['in_watchlist'] is True
    assert client.put('/api/watchlist/-8001').json()['in_watchlist'] is True
    client.put('/api/watchlist/-8002')
    assert [m['id'] for m in client.get('/api/watchlist').json()] == [-8002, -8001] or \
        {m['id'] for m in client.get('/api/watchlist').json()} == {-8001, -8002}
    assert client.delete('/api/watchlist/-8001').json()['in_watchlist'] is False
    assert [m['id'] for m in client.get('/api/watchlist').json()] == [-8002]


def test_play_records_view_returns_trailer_and_history(actor):
    client, session, user = actor
    body = client.post('/api/movies/-8001/play').json()
    assert body['trailer'] == {'key': 'abcDEF12345', 'name': 'Official Trailer'}
    assert body['subscription'] | {'expires_at': None} == {'plan': 'free', 'plan_name': 'Miễn phí',
        'expires_at': None, 'plays_used': 1, 'plays_limit': 5}
    assert session.scalar(select(WatchEvent).where(WatchEvent.user_id == user.id, WatchEvent.action == 'view'))
    history = client.get('/api/history').json()
    assert [(h['movie']['id'], h['views']) for h in history] == [(-8001, 1)]
    assert client.delete('/api/history/-8001').json() == []
    assert client.get('/api/history').json() == []


def test_free_plan_blocks_sixth_distinct_movie_but_allows_replay(actor):
    client, _, _ = actor
    for i in range(1, 6):
        assert client.post(f'/api/movies/-800{i}/play').status_code == 200
    assert client.post('/api/movies/-8003/play').status_code == 200  # replay does not use quota
    blocked = client.post('/api/movies/-8006/play')
    assert blocked.status_code == 402 and 'nâng cấp' in blocked.json()['detail']


def test_plans_listed_without_auth_state(actor):
    client, _, _ = actor
    plans = {p['id']: p for p in client.get('/api/billing/plans').json()}
    assert plans['free']['monthly_plays'] == 5 and plans['standard']['monthly_plays'] is None
    assert plans['standard']['price_vnd'] == 49000


def test_checkout_success_activates_plan_and_lifts_limit(actor):
    client, session, user = actor
    for i in range(1, 6):
        client.post(f'/api/movies/-800{i}/play')
    payment = client.post('/api/billing/checkout', json=GOOD)
    assert payment.status_code == 201
    assert payment.json()['card_last4'] == '4242' and payment.json()['status'] == 'succeeded'
    sub = client.get('/api/billing/subscription').json()
    assert sub['plan'] == 'standard' and sub['plays_limit'] is None
    assert client.post('/api/movies/-8006/play').status_code == 200
    assert [p['status'] for p in client.get('/api/billing/payments').json()] == ['succeeded']


def test_checkout_extends_same_plan_and_switches_plan(actor):
    client, session, user = actor
    client.post('/api/billing/checkout', json=GOOD)
    first = session.get(Subscription, user.id).expires_at
    client.post('/api/billing/checkout', json=GOOD)
    session.expire_all()
    assert session.get(Subscription, user.id).expires_at == first + timedelta(days=30)
    client.post('/api/billing/checkout', json=GOOD | {'plan': 'premium'})
    session.expire_all()
    assert session.get(Subscription, user.id).plan == 'premium'


def test_checkout_declined_card_records_declined_and_no_subscription(actor):
    client, session, user = actor
    response = client.post('/api/billing/checkout', json=GOOD | {'card_number': '4000 0000 0000 0002'})
    assert response.status_code == 402
    assert client.get('/api/billing/subscription').json()['plan'] == 'free'
    row = session.scalars(select(Payment).where(Payment.user_id == user.id)).one()
    assert (row.status, row.card_last4) == ('declined', '0002')


@pytest.mark.parametrize('patch', [
    {'plan': 'free'}, {'plan': 'gold'}, {'card_number': 'abcd efgh ijkl mnop'},
    {'exp': '13/30'}, {'exp': '01/20'}, {'cvc': '12'},
])
def test_checkout_validation_422(actor, patch):
    client, _, _ = actor
    assert client.post('/api/billing/checkout', json=GOOD | patch).status_code == 422


def test_checkout_never_stores_card_number_or_cvc(actor):
    client, session, user = actor
    client.post('/api/billing/checkout', json=GOOD)
    columns = {c.name for c in Payment.__table__.columns} | {c.name for c in Subscription.__table__.columns}
    assert not columns & {'card_number', 'number', 'cvc', 'exp'}
    assert '4242424242424242' not in str(client.get('/api/billing/payments').json())


def test_cancel_returns_to_free(actor):
    client, _, _ = actor
    client.post('/api/billing/checkout', json=GOOD)
    assert client.post('/api/billing/cancel').json()['plan'] == 'free'


def test_expired_subscription_is_free(actor):
    client, session, user = actor
    session.add(Subscription(user_id=user.id, plan='premium',
                             expires_at=datetime.now(timezone.utc) - timedelta(days=1)))
    session.commit()
    assert client.get('/api/billing/subscription').json()['plan'] == 'free'


def _free(session, id=-8101, stream_id='Sintel'):
    session.add(Movie(id=id, title='P20 Free Film', avg_rating=4, n_ratings=9, tmdb_id=None,
                      stream_id=stream_id, stream_license='CC BY 3.0', stream_credit='(c) Blender Foundation'))
    session.commit()


def test_free_movie_play_returns_stream_without_trailer(actor):
    client, session, _ = actor
    _free(session)
    body = client.post('/api/movies/-8101/play').json()
    assert body['trailer'] is None
    assert body['stream'] == {'embed_url': 'https://archive.org/embed/Sintel',
                              'source_url': 'https://archive.org/details/Sintel',
                              'license': 'CC BY 3.0', 'credit': '(c) Blender Foundation'}
    assert client.get('/api/movies/-8101').json()['is_free'] is True
    assert client.post('/api/movies/-8001/play').json()['stream'] is None


def test_free_movies_never_use_or_hit_the_free_plan_quota(actor):
    client, session, _ = actor
    _free(session)
    for i in range(1, 6):
        assert client.post(f'/api/movies/-800{i}/play').status_code == 200
    assert client.post('/api/movies/-8006/play').status_code == 402  # quota used up
    assert client.post('/api/movies/-8101/play').status_code == 200  # free film still plays
    assert client.get('/api/billing/subscription').json()['plays_used'] == 5


def test_free_filter_lists_only_free_movies(actor):
    client, session, _ = actor
    _free(session)
    items = client.get('/api/movies', params={'free': 'true', 'q': 'P20'}).json()['items']
    assert [m['id'] for m in items] == [-8101]
    assert client.get('/api/movies', params={'q': 'P20'}).json()['total'] == 9


def test_unsafe_stream_id_is_not_exposed(actor):
    client, session, _ = actor
    _free(session, stream_id='x"><script>')
    assert client.post('/api/movies/-8101/play').json()['stream'] is None
