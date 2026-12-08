"""Fill missing poster paths; credentials come exclusively from Settings."""
import argparse
from contextlib import contextmanager
import logging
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error('--limit must be non-negative')
    try:
        with SessionLocal() as session, httpx.Client() as client:
            counts = fetch_posters(session, client, args.limit)
    except Exception:
        print('Poster cache failed; check configuration and database availability.')
        return 1
    print(' '.join(f'{name}={count}' for name, count in counts.items()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
