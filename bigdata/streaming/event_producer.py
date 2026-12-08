"""Produce contract events, or print them without connecting to Kafka."""
import argparse
import csv
import json
import random
import time
from pathlib import Path

BOOTSTRAP = '192.168.100.31:9092,192.168.100.32:9092,192.168.100.33:9092'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default=BOOTSTRAP)
    parser.add_argument('--rate', type=float, default=1)
    parser.add_argument('--users', type=int, default=10)
    parser.add_argument('--duration', type=float, default=60)
    parser.add_argument('--scenario', choices=['random', 'horror'], default='random')
    parser.add_argument('--catalog', default=str(Path(__file__).resolve().parents[1] / 'data/processed/catalog.csv'))
    parser.add_argument('--print', dest='print_only', action='store_true')
    args = parser.parse_args()
    if args.rate <= 0 or args.users < 1 or args.duration <= 0:
        parser.error('rate, users and duration must be positive')
    with open(args.catalog, newline='', encoding='utf-8') as handle:
        catalog = list(csv.DictReader(handle))
    by_id = {int(row['movieId']): row for row in catalog}
    producer = None
    if not args.print_only:
        from kafka import KafkaProducer
        producer = KafkaProducer(bootstrap_servers=args.bootstrap.split(','), acks='all',
                                 key_serializer=lambda v: v.encode(),
                                 value_serializer=lambda v: json.dumps(v).encode())
    start = time.monotonic()
    index = 0
    try:
        while time.monotonic() - start < args.duration:
            if args.scenario == 'horror':
                if index == 3:
                    break
                movie = by_id[[8957, 39446, 103688][index]]
                user, interval = 'u-horror', 1.0
            else:
                movie = random.choices(catalog, weights=[int(r['n_ratings']) for r in catalog])[0]
                user, interval = f'u{random.randrange(args.users)}', 1 / args.rate
            event = dict(ts=int(time.time() * 1000), user_id=user, movie_id=int(movie['movieId']),
                         action='view', genres=movie['genres_str'].split('|'))
            if producer:
                producer.send('movie-events', key=user, value=event).get(timeout=30)
            else:
                print(json.dumps(event), flush=True)
            index += 1
            if args.scenario == 'horror' and index == 3:
                break
            time.sleep(max(0, min(start + index * interval - time.monotonic(),
                                 args.duration - (time.monotonic() - start))))
    finally:
        if producer:
            producer.flush()
            producer.close()


if __name__ == '__main__':
    main()
