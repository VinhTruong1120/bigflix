import httpx
import pytest

from app.config import get_settings
from app.services.tmdb import fetch_overview


@pytest.fixture(autouse=True)
def tmdb_env(monkeypatch):
    monkeypatch.setenv('TMDB_API_KEY', 'synthetic-test-token')
    monkeypatch.setenv('TMDB_BASE_URL', 'https://tmdb.invalid/3')
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_prefers_vietnamese_overview():
    seen = []
    def handler(request):
        seen.append(request.url.params['language'])
        return httpx.Response(200, json={'overview': 'Tóm tắt'})
    assert fetch_overview(5, _client(handler)) == 'Tóm tắt'
    assert seen == ['vi-VN']


def test_falls_back_to_english_then_empty():
    def handler(request):
        text = 'English text' if request.url.params['language'] == 'en-US' else ''
        return httpx.Response(200, json={'overview': text})
    assert fetch_overview(5, _client(handler)) == 'English text'
    assert fetch_overview(5, _client(lambda r: httpx.Response(200, json={'overview': ''}))) == ''


def test_404_is_empty_and_errors_are_none():
    assert fetch_overview(5, _client(lambda r: httpx.Response(404))) == ''
    assert fetch_overview(5, _client(lambda r: httpx.Response(500))) is None
    def boom(request):
        raise httpx.ConnectError('down', request=request)
    assert fetch_overview(5, _client(boom)) is None


def test_no_key_or_id_makes_no_request(monkeypatch):
    assert fetch_overview(None, _client(lambda r: pytest.fail('request made'))) is None
    monkeypatch.setenv('TMDB_API_KEY', '')
    get_settings.cache_clear()
    assert fetch_overview(5, _client(lambda r: pytest.fail('request made'))) is None


from app.services.tmdb import fetch_trailer


def test_trailer_prefers_official_youtube_trailer():
    results = [{'site': 'Vimeo', 'type': 'Trailer', 'key': 'v1'},
               {'site': 'YouTube', 'type': 'Teaser', 'key': 'teaser1', 'official': True},
               {'site': 'YouTube', 'type': 'Trailer', 'key': 'unoff1', 'official': False, 'name': 'Fan'},
               {'site': 'YouTube', 'type': 'Trailer', 'key': 'off1', 'official': True, 'name': 'Official'}]
    got = fetch_trailer(5, _client(lambda r: httpx.Response(200, json={'results': results})))
    assert got == {'key': 'off1', 'name': 'Official'}


def test_trailer_rejects_unsafe_key_and_handles_errors():
    bad = [{'site': 'YouTube', 'type': 'Trailer', 'key': '"><script>'}]
    assert fetch_trailer(5, _client(lambda r: httpx.Response(200, json={'results': bad}))) is None
    assert fetch_trailer(5, _client(lambda r: httpx.Response(500))) is None
