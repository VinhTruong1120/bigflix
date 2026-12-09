"""Run with bigdata/.venv/bin/python; temporary artifacts are always removed."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

from metrics_listener import MetricsListener

from recommender_core import event_gain, update_affinity, score_candidates, build_similar_boost

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'bigdata/data/processed/catalog.csv'
PYTHON = ROOT / 'bigdata/.venv/bin/python'


def main():
    with CATALOG.open(newline='', encoding='utf-8') as handle:
        candidates = [dict(movieId=int(r['movieId']), genres=r['genres_str'].split('|'),
                           avg_rating=float(r['avg_rating']), n_ratings=int(r['n_ratings']))
                      for r in csv.DictReader(handle)]
    movies = {r['movieId']: r for r in candidates}
    watched = [8957, 39446, 103688]
    affinity = {}
    events = []
    for index, mid in enumerate(watched):
        affinity = update_affinity(affinity, movies[mid]['genres'])
        events.append(dict(ts=1767000000000 + index * 1000, user_id='u-horror',
                           movie_id=mid, action='view', genres=movies[mid]['genres']))
    def check(ids):
        assert len(ids) == 10 and not set(ids).intersection(watched), ids
        count = sum('Horror' in movies[mid]['genres'] for mid in ids)
        assert count >= 8, (count, ids)
        return count
    count = check(score_candidates(affinity, candidates, watched))
    print(f'PASS core horror: {count}/10 Horror; watched excluded', flush=True)
    old = update_affinity(update_affinity({}, ['Comedy']), ['Comedy'])
    new = update_affinity(old, ['Horror'])
    assert old == {'Comedy': 1.9}
    assert abs(new['Comedy'] - 1.71) < 1e-9 and new['Horror'] == 1.0
    print('PASS decay: Comedy views 1.0 -> 1.9 -> 1.71 after Horror; Horror -> 1.0; input unchanged', flush=True)
    assert event_gain('view') == 1.0 and event_gain('like') == 2.0 and event_gain('dislike') == -1.5
    assert abs(event_gain('rate', 5) - 1.4) < 1e-9 and abs(event_gain('rate', 1) + 1.4) < 1e-9
    assert event_gain('rate', 3) == 0.0 and event_gain('rate', float('nan')) == 0.0 and event_gain('unknown') == 0.0
    print('PASS event_gain: like +2, dislike -1.5, rating stars -> -1.4..+1.4', flush=True)
    boost = build_similar_boost([1, 2], {1: [{'movieId': 3, 'score': .8}], 2: [{'movieId': 3, 'score': .6}]})
    assert abs(boost[3] - .7) < 1e-9
    sample = [dict(movieId=i, genres=['Comedy'], avg_rating=4., n_ratings=i) for i in [3, 4]]
    assert score_candidates({}, sample, []) == [4, 3]
    assert score_candidates({}, sample, [], boost) == [3, 4]
    assert score_candidates({}, sample, [3], boost, k=1) == [4]
    print('PASS similar boost: cosine * 0.5 accumulated; ranking, ties and exclusion', flush=True)
    progress = SimpleNamespace(timestamp='2026-10-29T00:00:00.000Z', batchId=7,
                               numInputRows=3, inputRowsPerSecond=1.5,
                               processedRowsPerSecond=2.5, durationMs={'triggerExecution': 42},
                               stateOperators=[SimpleNamespace(numRowsTotal=2),
                                               SimpleNamespace(numRowsTotal=3)])
    session = Mock()
    listener = MetricsListener(session, 'kafka', 'unused:9092', 'custom-metrics')
    listener.onQueryProgress(SimpleNamespace(progress=progress))
    rows, schema = session.createDataFrame.call_args.args
    assert rows[0][0] == 'progress' and schema == 'key string, value string'
    payload = json.loads(rows[0][1])
    assert payload['state_rows'] == 5 and payload['batch_duration_ms'] == 42
    assert payload['ts'] == 1793232000000
    writer = session.createDataFrame.return_value.selectExpr.return_value.write
    writer.format.assert_called_once_with('kafka')
    assert writer.format.return_value.option.call_args.args == ('kafka.bootstrap.servers', 'unused:9092')
    writer.format.return_value.option.return_value.option.assert_called_once_with('topic', 'custom-metrics')
    session.createDataFrame.side_effect = RuntimeError('test send failure')
    with patch('metrics_listener.LOG.warning') as warning:
        listener.onQueryProgress(SimpleNamespace(progress=progress))
        warning.assert_called_once()
    progress.stateOperators = []
    session.createDataFrame.side_effect = None
    listener.onQueryProgress(SimpleNamespace(progress=progress))
    assert json.loads(session.createDataFrame.call_args.args[0][0][1])['state_rows'] == 0
    print('PASS metrics Kafka writer: key, custom topic, timestamp, summed/empty state; send failure contained', flush=True)
    tmp_root = ROOT / 'bigdata/data/tmp'
    tmp_root.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='p04-', dir=tmp_root))
    try:
        inputs = work / 'events'
        inputs.mkdir()
        # Reverse arrival order exercises per-batch event-time sorting.
        for index, event in enumerate(reversed(events)):
            (inputs / f'{index}.json').write_text(json.dumps(event) + '\n')
        env = dict(os.environ, PYSPARK_PYTHON=str(PYTHON), PYSPARK_DRIVER_PYTHON=str(PYTHON),
                   SPARK_LOCAL_IP='127.0.0.1', TMPDIR=str(work),
                   PYTHONDONTWRITEBYTECODE='1',
                   PYSPARK_SUBMIT_ARGS=f'--master local[2] --conf spark.ui.enabled=false --conf spark.sql.shuffle.partitions=2 --conf spark.local.dir={work}/spark pyspark-shell')
        command = [str(PYTHON), str(ROOT / 'bigdata/streaming/recommender_stream.py'),
                   '--source', 'files', '--sink', 'files', '--catalog', str(CATALOG),
                   '--similar', str(work / 'missing.parquet'), '--input-dir', str(inputs),
                   '--output-dir', str(work / 'output'), '--checkpoint', str(work / 'checkpoint'), '--available-now',
                   '--metrics', 'file', '--metrics-dir', str(work / 'metrics')]
        result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
        if result.returncode:
            print(result.stdout, flush=True)
        assert result.returncode == 0, result.returncode
        metrics = [json.loads(file.read_text()) for file in (work / 'metrics').glob('*.json')]
        assert metrics, 'No streaming metrics received'
        integer_keys = {'ts', 'batch_id', 'num_input_rows', 'batch_duration_ms', 'state_rows'}
        float_keys = {'input_rows_per_sec', 'processed_rows_per_sec'}
        for metric in metrics:
            assert set(metric) == integer_keys | float_keys, metric
            assert all(type(metric[key]) is int for key in integer_keys), metric
            assert all(type(metric[key]) is float for key in float_keys), metric
            assert metric['batch_duration_ms'] >= 0, metric
        assert len(metrics) == 1 and metrics[0]['num_input_rows'] == 3, metrics
        assert metrics[0]['state_rows'] == 1, metrics
        print('PASS streaming metrics file: one batch, exact schema, numeric types, duration >= 0, input rows 3, state rows 1', flush=True)
        output = [json.loads(line) for file in (work / 'output').glob('batch-*/part-*') for line in file.read_text().splitlines()]
        assert len(output) == 3, output
        assert sorted(r['source_ts'] for r in output) == [r['ts'] for r in events]
        final = max(output, key=lambda r: r['source_ts'])
        count = check(final['movie_ids'])
        assert final['user_id'] == 'u-horror' and final['top_genres']
        assert final['movie_ids'] == score_candidates(affinity, candidates, watched)
        print(f'PASS streaming local[2]: 3 events, sorted source_ts, final {count}/10 Horror; watched excluded; missing similar supported', flush=True)
    finally:
        shutil.rmtree(work)
    print('PASS temporary test artifacts removed', flush=True)
    print('ALL PASS', flush=True)


if __name__ == '__main__':
    main()
