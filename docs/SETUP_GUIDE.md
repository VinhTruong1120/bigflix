# Hướng dẫn Cài đặt & Khởi chạy Dự án BigFlix (Dành cho Thành viên Nhóm)

Tài liệu này hướng dẫn từng bước để thành viên mới clone repo về là chạy được ngay theo **3 chế độ**:
1. **Chế độ 1 — Chạy Local bằng Docker Compose (nhanh nhất, không cần cụm 6 VM)**
2. **Chế độ 2 — Phát triển Local trực tiếp (Backend Python / Frontend Next.js + Mock + Unit Tests)**
3. **Chế độ 3 — Chạy Full Pipeline kết nối cụm 6 VM Big Data (ZooKeeper, Kafka, HDFS, Spark)**

---

## 1. Yêu cầu môi trường

| Công cụ | Phiên bản khuyến nghị | Dùng cho chế độ |
|---|---|---|
| **Docker & Docker Compose** | Docker Desktop (Compose v2.24+) | Chế độ 1, 3 |
| **Python** | 3.13 (cho backend), 3.10+ (cho `bigdata/`) | Chế độ 2, 3 |
| **Node.js & npm** | Node 22 LTS | Chế độ 2 |
| **Tailscale / SSH** | Kết nối tới `kvm-host` & subnet `192.168.100.0/24` | Chế độ 3 |

---

## 2. Cấu hình biến môi trường (`bigflix/.env`)

Chạy trong thư mục `bigflix/`:

```bash
cd bigflix
cp .env.example .env
```

### Ý nghĩa các nhóm biến quan trọng

| Biến | Giá trị mẫu (Docker Local) | Ghi chú |
|---|---|---|
| `POSTGRES_PASSWORD` | `bigflix_dev_password` | Mật khẩu DB Postgres (phải khớp với phần password trong `DATABASE_URL`) |
| `DATABASE_URL` | `postgresql+psycopg://bigflix:bigflix_dev_password@db:5432/bigflix` | Dùng host `db:5432` khi chạy Docker; đổi thành `127.0.0.1:54329` khi chạy Backend ngoài Docker |
| `JWT_SECRET` | *(tạo bằng `openssl rand -hex 32`)* | Khóa ký JWT đăng nhập |
| `JWT_EXPIRE_MINUTES` | `720` | Thời hạn token (phút) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / `admin123456` | Tài khoản admin được tạo/cập nhật khi chạy `scripts.seed` (mật khẩu >= 6 ký tự) |
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000` | URL Backend được build cứng vào bundle Next.js |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Các origin frontend được phép gọi API |
| `DATA_DIR` | `/data` | Trong Docker mount `../bigdata/data/processed` vào `/data`; ngoài Docker dùng `../../bigdata/data/processed` |
| `KAFKA_ENABLED` | `false` (local) / `true` (có cụm) | Tắt khi không nối cụm Kafka; bật khi kết nối cụm 6 VM |
| `KAFKA_BOOTSTRAP` | `192.168.100.31:9092,...` | 3 Kafka brokers trên `zk-node1..3` |
| `ZK_HOSTS` | `192.168.100.31:2181,...` | 3 ZooKeeper nodes trên `zk-node1..3` |
| `SPARK_MASTER_URL` / `SPARK_DRIVER_URL` | `http://192.168.100.168:8080` / `:4040` | Spark Standalone Master & Streaming Driver trên `hadoop-master` |
| `SPARK_WORKERS` / `HDFS_DATANODES` | `192.168.100.193,192.168.100.172` | 2 VM `hadoop-slave1` và `hadoop-slave2` |
| `HDFS_NAMENODE_URL` | `http://192.168.100.168:9870` | HDFS NameNode JMX/Web UI |
| `TMDB_API_KEY` | *(để trống nếu không cần)* | Tuỳ chọn để tải poster phim qua `scripts.fetch_posters` |

---

## 3. Chế độ 1 — Chạy nhanh bằng Docker Compose (Khuyên dùng)

```bash
cd bigflix
cp .env.example .env

# 1. Build và khởi chạy 3 container: db (Postgres 16), backend (FastAPI), frontend (Next.js)
docker compose up -d --build

# 2. Kiểm tra trạng thái container (đợi db healthy và backend đã chạy alembic upgrade head)
docker compose ps

# 3. Seed dữ liệu 5.000 phim, bảng tương tự ALS, metrics và tài khoản admin
docker compose exec backend python -m scripts.seed

# 4. Kiểm tra health
curl http://localhost:8000/api/health
# Kết quả mong đợi: {"status":"ok","db":true}
```

Truy cập:
- Web: http://localhost:3000
- Dashboard Admin: http://localhost:3000/dashboard
- API Docs: http://localhost:8000/docs

### Dừng và dọn dẹp
```bash
# Dừng nhưng giữ nguyên dữ liệu PostgreSQL
docker compose stop

# Xóa container nhưng vẫn giữ volume dữ liệu
docker compose down

# Xóa sạch cả dữ liệu PostgreSQL để seed lại từ đầu
docker compose down -v
```

---

## 4. Chế độ 2 — Phát triển Local & Chạy Test

### 4.1. Backend (`bigflix/backend`)
Yêu cầu PostgreSQL đang chạy (có thể bật riêng DB bằng `cd bigflix && docker compose up -d db`):

```bash
cd bigflix/backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Nạp biến môi trường (nhớ dùng host 127.0.0.1:54329 và DATA_DIR=../../bigdata/data/processed)
export DATABASE_URL='postgresql+psycopg://bigflix:bigflix_dev_password@127.0.0.1:54329/bigflix'
export JWT_SECRET='dev-local-secret-change-me'
export ADMIN_USERNAME='admin'
export ADMIN_PASSWORD='admin123456'
export KAFKA_ENABLED='false'
export DATA_DIR='../../bigdata/data/processed'

# Chạy migration & seed
alembic upgrade head
python -m scripts.seed

# Chạy bộ 112 unit/integration tests
pytest -q

# Chạy dev server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4.2. Frontend (`bigflix/frontend`)

**Chạy kết nối với Backend thật (`http://localhost:8000`):**
```bash
cd bigflix/frontend
npm ci
npm run dev
```

**Chạy độc lập với Mock Server (không cần Docker hay Backend):**
```bash
# Terminal 1
cd bigflix/frontend
ADMIN_USERNAME=admin ADMIN_PASSWORD=admin123456 npm run mock

# Terminal 2
cd bigflix/frontend
npm run dev
```

**Chạy kiểm thử Frontend (97 tests + typecheck + build):**
```bash
cd bigflix/frontend
npm test
npx tsc --noEmit
npm run build
```

---

## 5. Chế độ 3 — Kết nối Cụm 6 VM Big Data (Full Streaming Pipeline)

### 5.1. Khởi động nhanh toàn bộ cụm (nếu máy đã cấu hình SSH aliases trong `~/.ssh/config`)
Ở thư mục gốc repo có sẵn script:
```bash
./start-all.command   # Bật Docker -> 6 VM KVM -> ZK/Kafka -> HDFS/Spark -> Streaming -> Web
./stop-all.command    # Tắt phần Web/Airflow local (giữ nguyên cụm KVM)
```

### 5.2. Khởi động cụm thủ công theo đúng thứ tự
1. **Bật 6 VM trên `kvm-host`:**
   ```bash
   ssh kvm-host "virsh -c qemu:///system start dhcp-node zk-node1 zk-node2 zk-node3 hadoop-master hadoop-slave1 hadoop-slave2"
   ```
2. **Đảm bảo ZooKeeper & Kafka chạy trên `zk-node1..3`:**
   ```bash
   for n in zk-node1 zk-node2 zk-node3; do ssh $n "docker start zookeeper kafka"; done
   ```
   *(Nếu là cụm mới hoàn toàn, chạy `./bigdata/streaming/create_topics.sh` để tạo topic.)*
3. **Bật HDFS & Spark Standalone trên `hadoop-master`:**
   ```bash
   ssh hadoop-master "/usr/local/hadoop/sbin/start-dfs.sh && /usr/local/spark/sbin/start-all.sh"
   ssh hadoop-master "/usr/local/hadoop/bin/hdfs dfsadmin -safemode wait"
   ```
4. **Chạy job Spark Structured Streaming trên `hadoop-master`:**
   ```bash
   ssh hadoop-master "cd ~/bigdata/streaming && nohup ./run_stream.sh --source kafka --sink kafka --metrics kafka > stream.log 2>&1 < /dev/null &"
   ```
5. **Bật `KAFKA_ENABLED=true` trong `bigflix/.env`** rồi khởi động lại web:
   ```bash
   cd bigflix && docker compose up -d
   ```

### 5.3. Tái tạo dữ liệu MovieLens 25M & Huấn luyện lại ALS (tuỳ chọn)
Dữ liệu `ratings.parquet` (168 MB) không lưu trong Git. Nếu muốn chạy lại từ đầu toàn bộ pipeline dữ liệu:
```bash
# 1. Cài dependencies Python cho bigdata/
python3 -m venv bigdata/.venv
source bigdata/.venv/bin/activate
pip install -r bigdata/requirements.txt

# 2. Tải MovieLens 25M (~250 MB), tiền xử lý ra Parquet và đẩy lên HDFS
./bigdata/prep/download_movielens.sh
python bigdata/prep/prepare_movielens.py
./bigdata/prep/push_to_hdfs.sh

# 3. Huấn luyện ALS trên cụm Spark (chạy trên hadoop-master)
ssh hadoop-master "cd ~/bigdata/spark/als && ./run_als.sh --rank 12 --max-iter 8"
```

---

## 6. Deploy Server Production (`docker-compose.deploy.yml`)

Khi deploy lên server và mở qua domain công khai (ví dụ `https://bigflix.accesswear.me` qua Tailscale Serve + Cloudflare Tunnel):

1. Cập nhật domain trong `bigflix/docker-compose.deploy.yml`:
   - `frontend.build.args.NEXT_PUBLIC_API_BASE` = `https://<your-domain>`
   - `backend.environment.CORS_ORIGINS` = `https://<your-domain>`
2. Chạy compose với file override (chỉ bind `127.0.0.1:3000` và `127.0.0.1:8000`, không lộ port ra ngoài):
   ```bash
   cd bigflix
   docker compose -p bigflix -f docker-compose.yml -f docker-compose.deploy.yml up -d --build
   docker compose -p bigflix -f docker-compose.yml -f docker-compose.deploy.yml exec backend python -m scripts.seed
   ```

---

## 7. Xử lý các lỗi thường gặp (Troubleshooting)

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `Set POSTGRES_PASSWORD in environment` khi chạy `docker compose` | Chưa copy `.env.example` thành `.env` trong `bigflix/` | Chạy `cd bigflix && cp .env.example .env` |
| Backend báo lỗi kết nối Postgres (`password authentication failed`) | `POSTGRES_PASSWORD` không khớp mật khẩu trong `DATABASE_URL`, hoặc volume Postgres cũ dùng mật khẩu cũ | Kiểm tra 2 biến khớp nhau; nếu tạo lại DB local chạy `docker compose down -v && docker compose up -d` |
| Web không gọi được API khi mở qua domain công khai | `NEXT_PUBLIC_API_BASE` được build cứng lúc build image Docker | Sửa `NEXT_PUBLIC_API_BASE` và `CORS_ORIGINS`, sau đó **rebuild** frontend: `docker compose up -d --build frontend` |
| Backend chạy trên server khác không nối được tới VM `192.168.100.x` (`Connection refused`) | Firewall `LIBVIRT_FWI` / `DOCKER-USER` trên `kvm-host` chặn forward từ `tailscale0` sang `virbr-micro` | Chạy trên `kvm-host`: `sudo iptables -I LIBVIRT_FWI 1 -i tailscale0 -o virbr-micro -j ACCEPT && sudo iptables -I DOCKER-USER 1 -i tailscale0 -o virbr-micro -j ACCEPT && sudo iptables -I DOCKER-USER 1 -i virbr-micro -o tailscale0 -j ACCEPT` |
| Cổng `3000`, `8000` hoặc `54329` đã có tiến trình chiếm | Một instance cũ hoặc app khác đang chạy | Kiểm tra bằng `lsof -i :3000` / `:8000` và dừng tiến trình cũ |
| `scripts.seed` báo lỗi `Set ADMIN_USERNAME and ADMIN_PASSWORD` | Thiếu biến admin hoặc mật khẩu ngắn hơn 6 ký tự trong `.env` | Điền `ADMIN_USERNAME` và `ADMIN_PASSWORD` (>= 6 ký tự) rồi `docker compose up -d backend` |
