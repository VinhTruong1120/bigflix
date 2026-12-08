# BigFlix — Hệ thống Gợi ý Phim Thời gian thực trên nền tảng Big Data

Hệ thống gợi ý phim theo thời gian thực kết hợp **huấn luyện ALS offline (Spark MLlib + HDFS)** với **xử lý luồng trực tuyến (Kafka + ZooKeeper + Spark Structured Streaming)** và **ứng dụng web 3 lớp (Next.js 15 + FastAPI + PostgreSQL 16)** kèm Dashboard giám sát 13 node theo thời gian thực qua SSE.

## Kiến trúc tổng quan

```text
Next.js (:3000) ──POST /api/events──▶ FastAPI (:8000) ──▶ PostgreSQL 16 (:54329)
                                             │
                                             ▼ (key = u<id>, acks=all)
                                   Kafka: movie-events (3P, RF=3) ◀── ZooKeeper (3 nodes)
                                             │
                                             ▼ (micro-batch 2s)
HDFS (Parquet + Checkpoints) ◀──▶ Spark Structured Streaming (1 Master + 2 Workers)
                                             │
                                             ▼
                               Kafka: recommendations & stream-metrics
                                             │
                                             ▼ (manual commit)
Next.js (SSE realtime) ◀────────────── FastAPI (:8000)
```

## Cấu trúc thư mục

```text
.
├── bigflix/                        # Ứng dụng Web 3 lớp
│   ├── backend/                    # FastAPI, SQLAlchemy, Alembic, aiokafka, pytest (112 tests)
│   ├── frontend/                   # Next.js 15, TypeScript, Tailwind, Recharts, vitest (97 tests)
│   ├── docker-compose.yml          # Compose chạy local (Postgres + Backend + Frontend)
│   ├── docker-compose.deploy.yml   # Override deploy server (bind 127.0.0.1 + domain public)
│   ├── .env.example                # Mẫu biến môi trường đầy đủ
│   └── openapi.json                # Đặc tả OpenAPI của Backend
├── bigdata/                        # Pipeline Big Data
│   ├── prep/                       # Tải & tiền xử lý MovieLens 25M -> Parquet + đẩy lên HDFS
│   ├── spark/als/                  # Huấn luyện ALS offline (train_als.py, run_als.sh)
│   ├── streaming/                  # Spark Structured Streaming (recommender_stream.py, core, listener)
│   ├── airflow/dags/               # DAG điều phối pipeline (bigflix_pipeline.py)
│   └── data/processed/             # Dữ liệu seed nhỏ (~1.15 MB: catalog.csv, als_metrics.json, similar_items.parquet)
├── docs/
│   ├── SETUP_GUIDE.md              # Hướng dẫn cài đặt, chạy local, cụm KVM, deploy & xử lý lỗi
│   └── ARCHITECTURE_AND_THEORY.md  # Tài liệu chi tiết kiến trúc, toán học ALS/Hybrid & lý thuyết
├── start-all.command               # Script khởi động toàn bộ hệ thống (macOS + cụm KVM)
└── stop-all.command                # Script dừng dịch vụ web/Airflow trên máy local
```

## Chạy nhanh trong 3 phút (Docker Compose — không cần cụm KVM)

Dữ liệu seed (`catalog.csv`, `als_metrics.json`, `similar_items.parquet`) đã có sẵn trong repo nên thành viên mới có thể chạy ngay sau khi clone:

```bash
# 1. Tạo file biến môi trường từ mẫu
cd bigflix
cp .env.example .env

# 2. Build và khởi động PostgreSQL, FastAPI và Next.js
docker compose up -d --build

# 3. Seed 5.000 phim, độ tương tự ALS, chỉ số mô hình và tài khoản admin
docker compose exec backend python -m scripts.seed
```

Mở trình duyệt:
- **Web BigFlix:** http://localhost:3000 (đăng nhập mặc định theo `.env.example`: `admin` / `admin123456`)
- **Admin Dashboard:** http://localhost:3000/dashboard
- **Swagger API Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/api/health

> **Lưu ý:** Mặc định `.env.example` đặt `KAFKA_ENABLED=false` để chạy độc lập ngay trên máy cá nhân. Khi máy đã nối mạng vào cụm 6 VM Big Data (qua Tailscale hoặc LAN `192.168.100.0/24`), đổi `KAFKA_ENABLED=true` trong `bigflix/.env` rồi chạy lại `docker compose up -d`.

## Tài liệu chi tiết

- **Hướng dẫn cài đặt chi tiết cho thành viên (Local Dev, Mock FE, Cụm 6 VM, Deploy & Troubleshooting):** [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)
- **Kiến trúc hệ thống, lý thuyết Big Data & bộ câu hỏi phản biện:** [docs/ARCHITECTURE_AND_THEORY.md](docs/ARCHITECTURE_AND_THEORY.md)
