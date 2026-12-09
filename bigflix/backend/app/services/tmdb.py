"""Lazy TMDB lookups. The API key only ever goes in the query string of requests we send."""
import logging

import httpx

from app.config import get_settings

# httpx logs full request URLs at INFO, which would include the api_key query parameter.
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)

LANGUAGES = ('vi-VN', 'en-US')


def fetch_overview(tmdb_id: int | None, client: httpx.Client | None = None) -> str | None:
    """Return the synopsis ('' if TMDB has none, None if unavailable/error: do not cache None)."""
    settings = get_settings()
    if not settings.tmdb_api_key or tmdb_id is None:
        return None
    owns = client is None
    client = client or httpx.Client()
    try:
        for language in LANGUAGES:
            response = client.get(f'{settings.tmdb_base_url.rstrip("/")}/movie/{tmdb_id}',
                                  params={'api_key': settings.tmdb_api_key, 'language': language},
                                  follow_redirects=False, timeout=6.0)
            if response.status_code == 404:
                return ''
            if response.status_code != 200:
                return None
            text = response.json().get('overview')
            if isinstance(text, str) and text.strip():
                return text.strip()
        return ''
    except (httpx.HTTPError, ValueError, AttributeError):
        return None  # never surface exceptions: they can carry the credential URL
    finally:
        if owns:
            client.close()


def fetch_trailer(tmdb_id: int | None, client: httpx.Client | None = None) -> dict | None:
    """Best official YouTube trailer for a movie, or None."""
    settings = get_settings()
    if not settings.tmdb_api_key or tmdb_id is None:
        return None
    owns = client is None
    client = client or httpx.Client()
    try:
        videos = []
        for language in ('vi-VN', 'en-US'):
            response = client.get(f'{settings.tmdb_base_url.rstrip("/")}/movie/{tmdb_id}/videos',
                                  params={'api_key': settings.tmdb_api_key, 'language': language},
                                  follow_redirects=False, timeout=6.0)
            if response.status_code != 200:
                continue
            results = response.json().get('results')
            videos += [v for v in results if isinstance(v, dict)] if isinstance(results, list) else []
            if any(v.get('site') == 'YouTube' and v.get('type') == 'Trailer' for v in videos):
                break
        youtube = [v for v in videos if v.get('site') == 'YouTube' and isinstance(v.get('key'), str)
                   and v['key'].replace('-', '').replace('_', '').isalnum()]
        youtube.sort(key=lambda v: (v.get('type') != 'Trailer', not v.get('official', False)))
        if not youtube:
            return None
        return {'key': youtube[0]['key'], 'name': str(youtube[0].get('name') or 'Trailer')}
    except (httpx.HTTPError, ValueError, AttributeError):
        return None
    finally:
        if owns:
            client.close()
