#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

scp -r bigdata/data/processed hadoop-master:/tmp/movielens
ssh hadoop-master "/usr/local/hadoop/bin/hdfs dfs -mkdir -p /movielens && /usr/local/hadoop/bin/hdfs dfs -put -f /tmp/movielens/* /movielens/"
