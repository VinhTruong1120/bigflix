"""Spark 3.5.3 stateful recommendations; local files require no Kafka jars."""
import argparse
import json
import time
from pathlib import Path

from recommender_core import event_gain, update_affinity, score_candidates, build_similar_boost

BOOTSTRAP = '192.168.100.31:9092,192.168.100.32:9092,192.168.100.33:9092'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', choices=['kafka', 'files'], default='kafka')
    parser.add_argument('--bootstrap', default=BOOTSTRAP)
    parser.add_argument('--catalog', default='hdfs://hadoop-master:9000/movielens/catalog.csv')
    parser.add_argument('--similar', default='hdfs://hadoop-master:9000/movielens/similar_items.parquet')
    parser.add_argument('--checkpoint', default='hdfs://hadoop-master:9000/movielens/checkpoints/recs')
    parser.add_argument('--input-dir')
    parser.add_argument('--sink', choices=['kafka', 'console', 'files'], default='kafka')
    parser.add_argument('--output-dir')
    parser.add_argument('--available-now', action='store_true')
    parser.add_argument('--metrics', choices=['kafka', 'none', 'file'])
    parser.add_argument('--metrics-topic', default='stream-metrics')
    parser.add_argument('--metrics-dir')
    args = parser.parse_args()
    if args.source == 'files' and not args.input_dir:
        parser.error('--input-dir is required for files source')
    if args.sink == 'files' and not args.output_dir:
        parser.error('--output-dir is required for files sink')

    args.metrics = args.metrics or ('none' if args.source == 'files' else 'kafka')
    if args.metrics == 'file' and not args.metrics_dir:
        parser.error('--metrics-dir is required for file metrics')

    import pandas as pd
    from pyspark.sql import SparkSession, functions as F
    from pyspark.sql.streaming.state import GroupStateTimeout

    spark = SparkSession.builder.appName('genre-recommendations').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    if args.available_now:
        # Processing-time timeouts otherwise keep scheduling empty batches.
        spark.conf.set('spark.sql.streaming.noDataMicroBatches.enabled', 'false')
    spark.sparkContext.addPyFile(str(Path(__file__).with_name('recommender_core.py').resolve()))
    catalog = []
    for row in spark.read.option('header', True).csv(args.catalog).collect():
        catalog.append(dict(movieId=int(row.movieId), genres=(row.genres_str or '').split('|'),
                            avg_rating=float(row.avg_rating or 0), n_ratings=int(row.n_ratings or 0)))
    similar = {}
    path = spark._jvm.org.apache.hadoop.fs.Path(args.similar)
    if path.getFileSystem(spark._jsc.hadoopConfiguration()).exists(path):
        similar = {int(row.movieId): [v.asDict() for v in row.similar]
                   for row in spark.read.parquet(args.similar).collect()}
    candidates_bc = spark.sparkContext.broadcast(catalog)
    similar_bc = spark.sparkContext.broadcast(similar)
    event_schema = 'ts long, user_id string, movie_id int, action string, genres array<string>, value double'
    if args.source == 'files':
        events = spark.readStream.schema(event_schema).json(args.input_dir)
    else:
        raw = (spark.readStream.format('kafka').option('kafka.bootstrap.servers', args.bootstrap)
               .option('subscribe', 'movie-events').option('startingOffsets', 'latest')
               .option('failOnDataLoss', 'false').load())
        events = raw.select(F.from_json(F.col('value').cast('string'), event_schema).alias('e')).select('e.*')
    events = events.filter("user_id IS NOT NULL AND ts IS NOT NULL AND movie_id IS NOT NULL AND action IN ('view', 'detail', 'rate', 'like', 'dislike') AND genres IS NOT NULL")

    def recommend(key, batches, state):
        if state.hasTimedOut:
            state.remove()
            return
        affinity, watched = json.loads(state.get[0]) if state.exists else ({}, [])
        frames = list(batches)
        if not frames:
            return
        rows = pd.concat(frames).sort_values(['ts', 'movie_id'], kind='stable')
        output = []
        for event in rows.itertuples(index=False):
            affinity = update_affinity(affinity, list(event.genres), gain=event_gain(event.action, event.value))
            mid = int(event.movie_id)
            watched = [v for v in watched if v != mid] + [mid]
            watched = watched[-200:]
            ids = score_candidates(affinity, candidates_bc.value, set(watched),
                                   build_similar_boost(watched, similar_bc.value))
            payload = dict(user_id=str(key[0]), ts=int(time.time() * 1000),
                           top_genres=sorted(affinity.items(), key=lambda x: (-x[1], x[0])),
                           movie_ids=ids, source_ts=int(event.ts))
            output.append((str(key[0]), json.dumps(payload)))
        state.update((json.dumps([affinity, watched]),))
        state.setTimeoutDuration(24 * 60 * 60 * 1000)
        yield pd.DataFrame(output, columns=['key', 'value'])

    recs = events.groupBy('user_id').applyInPandasWithState(
        recommend, outputStructType='key string, value string', stateStructType='data string',
        outputMode='update', timeoutConf=GroupStateTimeout.ProcessingTimeTimeout)
    writer = recs.writeStream.outputMode('update').option('checkpointLocation', args.checkpoint)
    if args.sink == 'kafka':
        writer = writer.format('kafka').option('kafka.bootstrap.servers', args.bootstrap).option('topic', 'recommendations')
    elif args.sink == 'console':
        writer = writer.format('console').option('truncate', False)
    else:
        # Native file sink rejects update mode; foreachBatch preserves the stateful update contract.
        def write_batch(batch, batch_id):
            batch.select('value').write.mode('overwrite').text(f'{args.output_dir}/batch-{batch_id}')
        writer = writer.foreachBatch(write_batch)
    writer = writer.trigger(availableNow=True) if args.available_now else writer.trigger(processingTime='2 seconds')
    if args.metrics != 'none':
        from metrics_listener import MetricsListener
        listener = MetricsListener(spark, args.metrics, args.bootstrap,
                                   args.metrics_topic, args.metrics_dir)
        spark.streams.addListener(listener)
    try:
        writer.start().awaitTermination()
        # Progress callbacks are asynchronous, including the final availableNow batch.
        if args.metrics != 'none':
            listener.terminated.wait(timeout=30)
    finally:
        spark.stop()


if __name__ == '__main__':
    main()
