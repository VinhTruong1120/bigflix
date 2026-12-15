"""Run the real local training job, validate its artifacts, then remove scratch data."""
import csv
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import time

import pyarrow.parquet as pq


def main():
    root = Path(__file__).resolve().parents[3]
    scratch = root / 'bigdata/data/tmp/als_out'
    if scratch.exists():
        raise RuntimeError(f'Refusing to overwrite existing test output: {scratch}')
    env = os.environ.copy()
    env.update(PYSPARK_PYTHON=str(root / 'bigdata/.venv/bin/python'),
               SPARK_LOCAL_IP='127.0.0.1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    command = [str(root / 'bigdata/.venv/bin/spark-submit'), '--master', 'local[2]',
               '--driver-memory', '2g', '--conf', 'spark.ui.enabled=false',
               '--conf', 'spark.sql.shuffle.partitions=8', '--conf', 'spark.default.parallelism=8',
               '--conf', 'spark.ui.showConsoleProgress=false',
               '--conf', f'spark.local.dir={scratch}/spark-local',
               str(root / 'bigdata/spark/als/train_als.py'), '--ratings',
               str(root / 'bigdata/data/processed/ratings.parquet'), '--catalog',
               str(root / 'bigdata/data/processed/catalog.csv'), '--out-dir', str(scratch),
               '--sample-fraction', '0.02']
    started = time.monotonic()
    try:
        print('COMMAND ' + ' '.join(command), flush=True)
        subprocess.run(command, cwd=root, env=env, check=True)
        rows = pq.read_table(scratch / 'similar_items.parquet').to_pylist()
        with (root / 'bigdata/data/processed/catalog.csv').open() as f:
            catalog = {int(r['movieId']): r for r in csv.DictReader(f)}
        assert len(rows) == 5000 and {r['movieId'] for r in rows} == set(catalog)
        print('PASS: 5000 rows, exactly matching catalog')
        for r in rows:
            neighbours = r['similar']
            ids = [x['movieId'] for x in neighbours]
            assert len(ids) <= 20 and len(ids) == len(set(ids))
            assert r['movieId'] not in ids and set(ids) <= set(catalog)
            scores = [x['score'] for x in neighbours]
            assert all(math.isfinite(s) and -1 <= s <= 1 for s in scores)
            assert scores == sorted(scores, reverse=True)
        print('PASS: at most 20 unique catalog neighbours, no self, finite sorted cosine scores')
        metrics = json.loads((scratch / 'model/metrics.json').read_text())
        assert isinstance(metrics['rmse'], (int, float)) and math.isfinite(metrics['rmse'])
        assert isinstance(metrics['mae'], (int, float)) and math.isfinite(metrics['mae'])
        assert len(metrics['benchmarks']) == 4 and all(math.isfinite(b['rmse']) and math.isfinite(b['mae']) for b in metrics['benchmarks'])
        assert metrics['similar_rows'] == 5000
        assert sum(not r['similar'] for r in rows) == metrics['catalog_without_factors']
        assert (scratch / 'model/als/metadata').is_dir()
        print('PASS: finite RMSE, metrics agree with artifacts, saved ALS model metadata exists')
        print('METRICS ' + json.dumps(metrics, sort_keys=True))
        saw = next(r for r in rows if r['movieId'] == 8957)
        print('Saw (8957) | ' + catalog[8957]['genres_str'])
        for item in saw['similar'][:5]:
            movie = catalog[item['movieId']]
            print(f"  {item['movieId']} | {movie['title']} | {movie['genres_str']} | {item['score']:.6f}")
        assert saw['similar'], 'Saw has no factor; select another popular horror for inspection'
        print(f'PASS: all local checks ({time.monotonic() - started:.2f} seconds)')
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)
        print('CLEANUP: removed bigdata/data/tmp/als_out', flush=True)


if __name__ == '__main__':
    main()
