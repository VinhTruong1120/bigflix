"""Fill missing poster paths; credentials come exclusively from Settings."""
import argparse
from contextlib import contextmanager
import logging
import re
import time
from collections.abc import Callable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import SessionLocal
from app.models.movies import Movie


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.clock = clock
        self.sleep = sleep
        self.last = None

    def wait(self):
        if self.last is not None:
            remaining = 0.05 - (self.clock() - self.last)
            while remaining > 0:
                self.sleep(remaining)
                remaining = 0.05 - (self.clock() - self.last)
        self.last = self.clock()


@contextmanager
def _quiet_request():
    # HTTP debug logs can include query credentials. This is a sequential CLI.
    previous = logging.root.manager.disable
    logging.disable(max(previous, logging.CRITICAL))
    try:
        yield
    finally:
        logging.disable(previous)


def fetch_posters(session: Session, client: httpx.Client, limit: int | None = None,
                  *, rate_limiter: RateLimiter | None = None) -> dict[str, int]:
    if limit is not None and limit < 0:
        raise ValueError('limit must be non-negative')
    counts = dict(updated=0, missing=0, skipped=0)
    if limit == 0:
        return counts
    settings = Settings()
    if not settings.tmdb_api_key:
        raise ValueError('TMDB_API_KEY is required')
    limiter = rate_limiter if rate_limiter is not None else RateLimiter()
    query = select(Movie).order_by(Movie.id)
    if limit is not None:
        query = query.limit(limit)
    for movie in session.scalars(query):
        if movie.poster_path is not None or movie.tmdb_id is None:
            counts['skipped'] += 1
            continue
        path = None
        for attempt in range(4):
            limiter.wait()
            try:
                with _quiet_request():
                    response = client.get(
                        f'{settings.tmdb_base_url.rstrip("/")}/movie/{movie.tmdb_id}',
                        params={'api_key': settings.tmdb_api_key},
                        follow_redirects=False, timeout=10.0,
                    )
                if response.status_code == 404:
                    break
                if response.status_code == 429 or response.status_code >= 500:
                    continue
                if response.status_code != 200:
                    break
                value = response.json().get('poster_path')
                if (isinstance(value, str) and value.startswith('/')
                        and settings.tmdb_api_key not in value):
                    path = value
                break
            except (httpx.HTTPError, ValueError, AttributeError):
                # Never surface HTTP exceptions: they carry the credential URL.
                continue
        if path is None:
            counts['missing'] += 1
        else:
            movie.poster_path = path
            session.commit()  # Keep progress if a later request or run fails.
            counts['updated'] += 1
    return counts

_ARTICLE_SUFFIX = re.compile(r'^(.*), (The|A|An|Les|Le|La|Il|Das|Der|Die|El|Los|Las)$')


def clean_title(title: str) -> str:
    """MovieLens title -> TMDB search query: 'Matrix, The (1999)' -> 'The Matrix'."""
    text = re.sub(r'\s*\(\d{4}\)\s*$', '', title).strip()
    text = re.sub(r'\s*\([^)]*\)', '', text).strip() or text  # drop alternative titles
    match = _ARTICLE_SUFFIX.match(text)
    return f'{match.group(2)} {match.group(1)}' if match else text


def _search(client: httpx.Client, settings: Settings, limiter: RateLimiter,
            query: str, year: int | None) -> list:
    params = {'api_key': settings.tmdb_api_key, 'query': query, 'include_adult': 'false'}
    if year is not None:
        params['year'] = year
    for _ in range(4):
        limiter.wait()
        try:
            with _quiet_request():
                response = client.get(f'{settings.tmdb_base_url.rstrip("/")}/search/movie',
                                      params=params, follow_redirects=False, timeout=10.0)
            if response.status_code == 429 or response.status_code >= 500:
                continue
            if response.status_code != 200:
                return []
            results = response.json().get('results')
            return results if isinstance(results, list) else []
        except (httpx.HTTPError, ValueError, AttributeError):
            continue  # never surface HTTP exceptions: they carry the credential URL
    return []


def _pick_poster(results: list, year: int | None, api_key: str) -> str | None:
    for item in results:
        if not isinstance(item, dict):
            continue
        path = item.get('poster_path')
        if not (isinstance(path, str) and path.startswith('/') and api_key not in path):
            continue
        released = str(item.get('release_date') or '')[:4]
        if year is not None and released.isdigit() and abs(int(released) - year) > 1:
            continue
        return path
    return None


def search_posters(session: Session, client: httpx.Client, limit: int | None = None,
                   *, rate_limiter: RateLimiter | None = None) -> dict[str, int]:
    """Second pass: look up still-missing posters by cleaned title and year."""
    if limit is not None and limit < 0:
        raise ValueError('limit must be non-negative')
    counts = dict(updated=0, missing=0, skipped=0)
    if limit == 0:
        return counts
    settings = Settings()
    if not settings.tmdb_api_key:
        raise ValueError('TMDB_API_KEY is required')
    limiter = rate_limiter if rate_limiter is not None else RateLimiter()
    query = select(Movie).where(Movie.poster_path.is_(None)).order_by(Movie.id)
    if limit is not None:
        query = query.limit(limit)
    for movie in session.scalars(query).all():
        name = clean_title(movie.title)
        path = None
        for year in ([movie.year, None] if movie.year is not None else [None]):
            path = _pick_poster(_search(client, settings, limiter, name, year), movie.year,
                                settings.tmdb_api_key)
            if path:
                break
        if path is None:
            counts['missing'] += 1
        else:
            movie.poster_path = path
            session.commit()  # keep progress if a later request fails
            counts['updated'] += 1
    return counts


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=None)
    parser.add_argument('--search-missing', action='store_true',
                        help='look up missing posters by title and year instead of tmdb_id')
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error('--limit must be non-negative')
    try:
        with SessionLocal() as session, httpx.Client() as client:
            run = search_posters if args.search_missing else fetch_posters
            counts = run(session, client, args.limit)
    except Exception:
        print('Poster cache failed; check configuration and database availability.')
        return 1
    print(' '.join(f'{name}={count}' for name, count in counts.items()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
