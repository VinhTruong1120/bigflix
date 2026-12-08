#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "${SPARK_HOME:-/usr/local/spark}/bin/spark-submit" \
  --master "${SPARK_MASTER:-spark://hadoop-master:7077}" \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3 \
  --driver-memory 1g --executor-memory 1g \
  --conf spark.sql.shuffle.partitions=4 \
  --conf spark.executor.cores=2 \
  --total-executor-cores 4 \
  --conf spark.sql.streaming.noDataMicroBatches.enabled=false \
  --py-files "$SCRIPT_DIR/recommender_core.py,$SCRIPT_DIR/metrics_listener.py" \
  "$SCRIPT_DIR/recommender_stream.py" "$@"
