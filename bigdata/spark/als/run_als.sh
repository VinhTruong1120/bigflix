#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/local/spark/bin/spark-submit \
  --master "${SPARK_MASTER:-spark://hadoop-master:7077}" \
  --driver-memory 1g --executor-memory "${EXECUTOR_MEMORY:-1g}" \
  --conf spark.sql.shuffle.partitions=${SHUFFLE_PARTITIONS:-48} \
  --conf spark.default.parallelism=${SHUFFLE_PARTITIONS:-48} \
  --conf spark.memory.fraction=0.6 \
  "$SCRIPT_DIR/train_als.py" "$@"
