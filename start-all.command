#!/usr/bin/env bash
# Khởi động toàn bộ hệ thống BigFlix: Docker -> VM KVM -> ZooKeeper/Kafka -> HDFS/Spark
# -> job streaming -> BigFlix (web) -> Airflow. Chạy lại nhiều lần vẫn an toàn (bước nào
# đã chạy thì bỏ qua).
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SSH="ssh -o ConnectTimeout=10 -o BatchMode=yes"
VIRSH="$SSH kvm-host virsh -c qemu:///system"
HADOOP_ENV='export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64 HADOOP_HOME=/usr/local/hadoop SPARK_HOME=/usr/local/spark; export PATH=$PATH:$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$SPARK_HOME/sbin'

step() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32mOK\033[0m   %s\n' "$*"; }
warn() { printf '  \033[33mWARN\033[0m %s\n' "$*"; }

# wait_for <giây> <mô tả> <lệnh...>: thử lại mỗi 3 giây tới khi lệnh thành công
wait_for() {
  local limit=$1 label=$2; shift 2
  local t=0
  until "$@" >/dev/null 2>&1; do
    t=$((t + 3)); [ $t -ge "$limit" ] && { warn "quá hạn chờ: $label"; return 1; }
    sleep 3
  done
  ok "$label"
}

CLUSTER=1

# 1. Docker Desktop
step "1/7 Docker Desktop"
if ! docker info >/dev/null 2>&1; then
  open -a Docker
  wait_for 180 "Docker sẵn sàng" docker info || warn "Docker chưa chạy, BigFlix sẽ không lên"
else
  ok "Docker đang chạy"
fi

# 2. VM trên KVM host
step "2/7 Máy ảo KVM (dhcp-node, zk-node1-3, hadoop-master/slave1/slave2)"
if ! $SSH kvm-host true 2>/dev/null; then
  warn "không SSH được kvm-host (192.168.1.8): kiểm tra mạng/Tailscale. Bỏ qua phần cụm."
  CLUSTER=0
else
  started_dhcp=0
  for vm in dhcp-node zk-node1 zk-node2 zk-node3 hadoop-master hadoop-slave1 hadoop-slave2; do
    if [ "$($VIRSH domstate $vm 2>/dev/null | tr -d '\r')" = "running" ]; then
      ok "$vm đang chạy"
    else
      $VIRSH start $vm >/dev/null 2>&1 && ok "đã bật $vm" || warn "không bật được $vm"
      # dhcp-node phải lên trước để các VM còn lại nhận IP
      [ "$vm" = "dhcp-node" ] && started_dhcp=1 && sleep 20
    fi
  done
  for n in zk-node1 zk-node2 zk-node3 hadoop-master hadoop-slave1 hadoop-slave2; do
    wait_for 180 "SSH $n" $SSH $n true || CLUSTER=0
  done
fi

if [ "$CLUSTER" = 1 ]; then
  # 3. ZooKeeper rồi Kafka
  step "3/7 ZooKeeper và Kafka (Docker trên zk-node1-3)"
  for n in zk-node1 zk-node2 zk-node3; do $SSH $n 'docker start zookeeper' >/dev/null 2>&1; done
  sleep 5
  for n in zk-node1 zk-node2 zk-node3; do $SSH $n 'docker start kafka' >/dev/null 2>&1; done
  wait_for 120 "Kafka trả lời, 3 topic có mặt" \
    $SSH zk-node1 "docker exec kafka kafka-topics --bootstrap-server 192.168.100.31:9092 --list | grep -q movie-events"

  # 4. HDFS và Spark standalone
  step "4/7 HDFS và Spark standalone (hadoop-master)"
  $SSH hadoop-master "$HADOOP_ENV; start-dfs.sh; /usr/local/spark/sbin/start-all.sh" 2>&1 | grep -viE "warn|^$" | sed 's/^/  /' | tail -8
  wait_for 120 "HDFS ra khỏi safe mode" \
    $SSH hadoop-master "$HADOOP_ENV; hdfs dfsadmin -safemode get | grep -q OFF"
  printf '  DataNode live: '
  $SSH hadoop-master "$HADOOP_ENV; hdfs dfsadmin -report | grep -m1 'Live datanodes'"

  # 5. Job streaming
  step "5/7 Job Spark Structured Streaming"
  if $SSH hadoop-master 'pgrep -f "[r]ecommender_stream.py"' >/dev/null 2>&1; then
    ok "job streaming đang chạy"
  else
    $SSH hadoop-master "$HADOOP_ENV; cd ~/bigdata/streaming && setsid nohup ./run_stream.sh --source kafka --sink kafka --metrics kafka > stream.log 2>&1 < /dev/null &" >/dev/null 2>&1
    sleep 25
    if $SSH hadoop-master 'pgrep -f "[r]ecommender_stream.py"' >/dev/null 2>&1; then
      ok "đã chạy job streaming (log: hadoop-master:~/bigdata/streaming/stream.log, cần thêm ~30 giây để nhận event)"
    else
      warn "job streaming không lên, xem: ssh hadoop-master 'tail -30 ~/bigdata/streaming/stream.log'"
    fi
  fi
else
  step "3-5/7 Bỏ qua ZooKeeper/Kafka, HDFS/Spark, streaming (cụm không truy cập được)"
fi

# 6. BigFlix (Postgres, backend, frontend)
step "6/7 BigFlix web (docker compose)"
if docker info >/dev/null 2>&1; then
  (cd "$ROOT/bigflix" && docker compose up -d 2>&1 | sed 's/^/  /' | tail -6)
  wait_for 120 "backend http://localhost:8000/api/health" curl -sf http://localhost:8000/api/health
  wait_for 60  "frontend http://localhost:3000" curl -sf http://localhost:3000/
fi

# 7. Airflow
step "7/7 Airflow (cổng 8081)"
if curl -sf http://localhost:8081/health >/dev/null 2>&1; then
  ok "Airflow đang chạy"
else
  # standalone gọi lệnh 'airflow' theo PATH, nên phải thêm venv vào PATH
  export PATH="$ROOT/bigdata/.venv-airflow/bin:$PATH"
  export AIRFLOW_HOME="$ROOT/bigdata/airflow" AIRFLOW__WEBSERVER__WEB_SERVER_PORT=8081
  pkill -f "venv-airflow" 2>/dev/null; sleep 2
  nohup airflow standalone > "$AIRFLOW_HOME/standalone.log" 2>&1 &
  wait_for 150 "Airflow http://localhost:8081" curl -sf http://localhost:8081/health
fi

step "Tóm tắt"
echo "  BigFlix : http://localhost:3000   (API http://localhost:8000/docs)"
echo "  Airflow : http://localhost:8081   (admin, mật khẩu trong bigdata/airflow/standalone_admin_password.txt)"
[ "$CLUSTER" = 1 ] && echo "  Cụm     : ssh hadoop-master | zk-node1..3  (Spark UI cổng 8080, HDFS UI cổng 9870 trên hadoop-master)"
open http://localhost:3000 2>/dev/null
echo
read -n 1 -s -r -p "Xong. Nhấn phím bất kỳ để đóng cửa sổ này (các dịch vụ vẫn chạy nền)."
echo
