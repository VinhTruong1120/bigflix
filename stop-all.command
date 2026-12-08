#!/usr/bin/env bash
# Tắt các dịch vụ chạy trên Mac: Airflow và BigFlix (Postgres, backend, frontend).
# Không đụng tới cụm trên KVM host (VM, Kafka, ZooKeeper, HDFS, Spark, job streaming).
# Không xoá dữ liệu: volume Postgres được giữ nguyên.
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

step() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32mOK\033[0m   %s\n' "$*"; }

step "1/2 Airflow"
if pkill -f "venv-airflow" 2>/dev/null; then ok "đã tắt Airflow"; else ok "Airflow không chạy"; fi

# stop giữ nguyên container và volume (không dùng 'down -v')
step "2/2 BigFlix (docker compose stop)"
if docker info >/dev/null 2>&1; then
  (cd "$ROOT/bigflix" && docker compose stop 2>&1 | sed 's/^/  /' | tail -5)
else
  ok "Docker không chạy"
fi

echo
echo "  Cụm trên KVM host vẫn chạy nguyên."
read -n 1 -s -r -p "Xong. Nhấn phím bất kỳ để đóng cửa sổ này."
echo
