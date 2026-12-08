#!/usr/bin/env bash
set -euo pipefail
ssh zk-node1 'docker exec kafka kafka-topics --bootstrap-server 192.168.100.31:9092 --create --if-not-exists --topic recommendations --partitions 3 --replication-factor 3'
