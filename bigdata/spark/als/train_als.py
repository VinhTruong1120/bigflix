"""Train explicit ALS and export bounded catalog cosine neighbours."""
import argparse
import json
import math
import time

from pyspark import StorageLevel
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml.recommendation import ALS
from pyspark.sql import SparkSession, functions as F


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ratings', default='hdfs:///movielens/ratings.parquet')
    p.add_argument('--catalog', default='hdfs:///movielens/catalog.csv')
    p.add_argument('--out-dir', default='hdfs:///movielens')
    p.add_argument('--min-user-ratings', type=int, default=20)
    p.add_argument('--min-movie-ratings', type=int, default=50)
    p.add_argument('--rank', type=int, default=16)
    p.add_argument('--max-iter', type=int, default=8)
    p.add_argument('--reg', type=float, default=0.1)
    p.add_argument('--sample-fraction', type=float, default=1.0)
    a = p.parse_args()
    if not (0 < a.sample_fraction <= 1) or min(a.rank, a.max_iter, a.min_user_ratings, a.min_movie_ratings) < 1 or a.reg < 0:
        p.error('Invalid sampling fraction, counts, rank, iterations or regularization')
    return a


def main():
    a = arguments()
    spark = SparkSession.builder.appName('MovieLens ALS').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    out = a.out_dir.rstrip('/')
    checkpoint = out + '/checkpoints/als'
    spark.sparkContext.setCheckpointDir(checkpoint)
    try:
        ratings = spark.read.parquet(a.ratings).select(
            F.col('userId').cast('int'), F.col('movieId').cast('int'), F.col('rating').cast('float'))
        ratings = ratings.dropna().filter('userId >= 0 AND movieId >= 0 AND rating >= 0')
        if a.sample_fraction < 1:
            ratings = ratings.sample(False, a.sample_fraction, seed=23)
        # Apply thresholds to the sampled input, before splitting, without collecting users.
        users = ratings.groupBy('userId').count().filter(F.col('count') >= a.min_user_ratings).select('userId')
        movies = ratings.groupBy('movieId').count().filter(F.col('count') >= a.min_movie_ratings).select('movieId')
        ratings = ratings.join(users, 'userId', 'left_semi').join(movies, 'movieId', 'left_semi').persist(StorageLevel.MEMORY_AND_DISK)
        n_users = ratings.select('userId').distinct().count()
        n_movies = ratings.select('movieId').distinct().count()
        train, test = [x.persist(StorageLevel.MEMORY_AND_DISK) for x in ratings.randomSplit([0.9, 0.1], seed=23)]
        n_train, n_test = train.count(), test.count()
        if not n_train or not n_test:
            raise ValueError('Filtering produced an empty train/test split')
        als = ALS(userCol='userId', itemCol='movieId', ratingCol='rating', rank=a.rank,
                  maxIter=a.max_iter, regParam=a.reg, implicitPrefs=False,
                  coldStartStrategy='drop', nonnegative=True, seed=23,
                  numUserBlocks=8, numItemBlocks=8, blockSize=1024)
        als.setCheckpointInterval(2)
        started = time.monotonic()
        model = als.fit(train)
        train_seconds = time.monotonic() - started
        predictions = model.transform(test).persist(StorageLevel.MEMORY_AND_DISK)
        n_evaluated = predictions.count()
        if not n_evaluated:
            raise ValueError('No test predictions remain after cold-start removal')
        rmse_eval = RegressionEvaluator(labelCol='rating', predictionCol='prediction', metricName='rmse')
        mae_eval = RegressionEvaluator(labelCol='rating', predictionCol='prediction', metricName='mae')
        rmse = rmse_eval.evaluate(predictions)
        mae = mae_eval.evaluate(predictions)
        if not (math.isfinite(rmse) and math.isfinite(mae)):
            raise ValueError('Non-finite test RMSE/MAE')

        # Evaluate 3 canonical baselines on the exact same evaluated test rows.
        eval_base = predictions.select('userId', 'movieId', 'rating')
        global_mean = float(train.agg(F.avg('rating')).first()[0])
        gm_df = eval_base.withColumn('prediction', F.lit(global_mean))
        gm_rmse, gm_mae = rmse_eval.evaluate(gm_df), mae_eval.evaluate(gm_df)

        movie_means = train.groupBy('movieId').agg(F.avg('rating').alias('movie_mean'))
        mm_df = eval_base.join(movie_means, 'movieId', 'left').withColumn(
            'prediction', F.coalesce(F.col('movie_mean'), F.lit(global_mean)))
        mm_rmse, mm_mae = rmse_eval.evaluate(mm_df), mae_eval.evaluate(mm_df)

        movie_bias = movie_means.select('movieId', (F.col('movie_mean') - F.lit(global_mean)).alias('b_i'))
        user_bias = (train.join(movie_bias, 'movieId', 'left')
                     .withColumn('resid', F.col('rating') - F.lit(global_mean) - F.coalesce(F.col('b_i'), F.lit(0.0)))
                     .groupBy('userId').agg(F.avg('resid').alias('b_u')))
        bias_df = (eval_base.join(movie_bias, 'movieId', 'left').join(user_bias, 'userId', 'left')
                   .withColumn('raw_pred', F.lit(global_mean) + F.coalesce(F.col('b_i'), F.lit(0.0)) + F.coalesce(F.col('b_u'), F.lit(0.0)))
                   .withColumn('prediction', F.least(F.lit(5.0), F.greatest(F.lit(0.5), F.col('raw_pred')))))
        bias_rmse, bias_mae = rmse_eval.evaluate(bias_df), mae_eval.evaluate(bias_df)

        benchmarks = [
            dict(id='global_mean', name='Global Mean (μ)', rmse=gm_rmse, mae=gm_mae, is_primary=False),
            dict(id='movie_mean', name='Movie Mean (μᵢ)', rmse=mm_rmse, mae=mm_mae, is_primary=False),
            dict(id='user_item_bias', name='User + Movie Bias (μ + bᵤ + bᵢ)', rmse=bias_rmse, mae=bias_mae, is_primary=False),
            dict(id='als', name=f'Spark ALS (rank={a.rank}, reg={a.reg})', rmse=rmse, mae=mae, is_primary=True),
        ]
        predictions.unpersist()
        train.unpersist()
        test.unpersist()
        ratings.unpersist()
        model.write().overwrite().save(out + '/model/als')
        catalog = spark.read.option('header', True).csv(a.catalog).select(F.col('movieId').cast('int')).distinct()
        if catalog.count() != 5000 or catalog.filter('movieId IS NULL').count():
            raise ValueError('Catalog must contain exactly 5000 unique integer movieIds')
        factors = model.itemFactors.join(catalog, model.itemFactors.id == catalog.movieId).select('id', 'features').orderBy('id').collect()
        import numpy as np
        ids = np.array([r.id for r in factors], dtype=np.int32)
        matrix = np.array([r.features for r in factors], dtype=np.float32).reshape((-1, a.rank))
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        matrix = matrix / np.where(norms > 0, norms, 1)
        broadcast = spark.sparkContext.broadcast((ids, matrix))

        def neighbours(rows):
            import itertools
            import numpy as np
            item_ids, vectors = broadcast.value
            positions = {int(v): i for i, v in enumerate(item_ids)}
            while True:
                batch = list(itertools.islice(rows, 64))
                if not batch:
                    break
                present = [r.movieId for r in batch if r.movieId in positions]
                scores = vectors[[positions[v] for v in present]] @ vectors.T
                results = {}
                for movie_id, values in zip(present, scores):
                    values[positions[movie_id]] = -np.inf
                    # Stable tie handling makes exported rankings reproducible.
                    best = np.lexsort((item_ids, -values))[:min(20, max(0, len(item_ids) - 1))]
                    results[movie_id] = [(int(item_ids[i]), float(np.clip(values[i], -1, 1))) for i in best]
                for row in batch:
                    yield (row.movieId, results.get(row.movieId, []))

        similar = spark.createDataFrame(catalog.repartition(8).rdd.mapPartitions(neighbours),
                                       'movieId int, similar array<struct<movieId:int,score:float>>')
        similar.write.mode('overwrite').parquet(out + '/similar_items.parquet')
        similar_rows = spark.read.parquet(out + '/similar_items.parquet').count()
        broadcast.destroy()
        metrics = dict(rmse=rmse, mae=mae, rank=a.rank, max_iter=a.max_iter, reg=a.reg,
                       n_train=n_train, n_test=n_test, n_users=n_users, n_movies=n_movies,
                       similar_rows=similar_rows, train_seconds=train_seconds,
                       catalog_without_factors=5000 - len(ids), n_test_evaluated=n_evaluated,
                       benchmarks=benchmarks)
        # Hadoop FS writes one JSON file for both local paths and HDFS URIs.
        path = spark._jvm.org.apache.hadoop.fs.Path(out + '/model/metrics.json')
        fs = path.getFileSystem(spark._jsc.hadoopConfiguration())
        stream = fs.create(path, True)
        try:
            stream.write(bytearray((json.dumps(metrics, indent=2, allow_nan=False) + '\n').encode()))
        finally:
            stream.close()
        print('METRICS ' + json.dumps(metrics, sort_keys=True), flush=True)
    finally:
        spark.stop()


if __name__ == '__main__':
    main()
