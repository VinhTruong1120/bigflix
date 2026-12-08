# Tài liệu Kiến trúc & Lý thuyết Đồ án Big Data — BigFlix

> **Đề tài:** Hệ thống gợi ý phim thời gian thực trên nền tảng Big Data (**BigFlix**)  
> **Nhóm thực hiện:** Trương Hoàng Phước Vinh (2001231043) · Bùi Thị Vấn (2001231031)  
> **Mục đích tài liệu:** Giải thích đầy đủ từ lý thuyết nền tảng đến cách cài đặt thực tế trong mã nguồn và hạ tầng, phục vụ ôn tập & bảo vệ đồ án.

---

## 1. Bức tranh tổng thể & Kiến trúc hệ thống

### 1.1. Bài toán và mô hình lai (Hybrid / Lambda-style Architecture)
Hệ thống gợi ý truyền thống thường gặp 2 cực đoan:
- **Chỉ dùng Batch (Offline):** Huấn luyện mô hình (như ALS) trên hàng chục triệu đánh giá giúp hiểu sâu hành vi dài hạn, nhưng **không phản ứng kịp** khi người dùng vừa đổi gu xem phim ngay trong phiên hiện tại.
- **Chỉ dùng Online (Streaming):** Cập nhật nhanh theo hành động vừa bấm, nhưng thiếu tri thức cộng tác (Collaborative Filtering) từ hàng trăm nghìn người dùng khác.

**BigFlix giải quyết bằng kiến trúc 2 nhánh kết hợp:**
1. **Nhánh Offline (Batch Layer — Spark MLlib + HDFS):** Đọc bộ dữ liệu **MovieLens 25M** dạng Parquet trên HDFS, huấn luyện mô hình **ALS** để trích xuất ma trận đặc trưng ẩn của phim, sau đó tính trước **Top 20 phim tương tự nhất** (Cosine Similarity) cho từng phim trong catalog 5.000 phim và lưu vào `similar_items.parquet`.
2. **Nhánh Online (Speed Layer — Kafka + Spark Structured Streaming):** Mỗi cú bấm xem phim trên web đi qua FastAPI -> Kafka (`movie-events`) -> Spark Structured Streaming (giữ trạng thái sở thích thể loại của từng user + kết hợp bảng `similar_items.parquet` từ ALS) -> ghi Top 10 gợi ý mới vào Kafka (`recommendations`) -> FastAPI đọc về, lưu PostgreSQL và đẩy tức thời lên trình duyệt qua **SSE (Server-Sent Events)** trong khoảng **2–3 giây**.

### 1.2. Sơ đồ luồng dữ liệu End-to-End

```mermaid
flowchart LR
    U["Trình duyệt (Next.js 15)"] -->|"1. POST /api/events (HTTP 202)"| API["FastAPI Backend"]
    API -->|"Lưu lịch sử xem"| PG[("PostgreSQL 16")]
    API -->|"2. Produce (key=u<id>, acks=all)"| K1["Kafka: movie-events (3P, RF=3)"]
    K1 -->|"3. Micro-batch 2s"| SS["Spark Structured Streaming (applyInPandasWithState)"]
    HDFS[("HDFS 3.3.6: catalog.csv, similar_items.parquet, checkpoints")] -.->|"Broadcast & Checkpoint"| SS
    SS -->|"4. Produce Top 10 recs"| K2["Kafka: recommendations (3P, RF=3)"]
    SS -->|"StreamingQueryListener"| K3["Kafka: stream-metrics (1P, RF=3)"]
    K2 -->|"5. Consumer (manual commit)"| API
    K3 -->|"Metrics Consumer"| API
    API -->|"Upsert gợi ý"| PG
    API -->|"6. SSE: /api/recommendations/stream"| U
    API -->|"SSE: /api/ops/pipeline/stream"| D["Admin Dashboard (/dashboard)"]
    ZK["ZooKeeper 3.9 (3 nodes Quorum)"] -.->|"Metadata & Controller Election"| K1
```

### 1.3. Chuỗi thời gian (Sequence) của một lượt xem phim

```mermaid
sequenceDiagram
    participant Browser as Trình duyệt (Next.js)
    participant API as FastAPI Backend
    participant PG as PostgreSQL
    participant Kafka as Kafka Cluster (3 brokers)
    participant Spark as Spark Streaming (2 workers)

    Browser->>API: POST /api/events {movie_id, action="view"}
    Note over API: Gắn source_ts = UTC ms
    API->>PG: INSERT watch_event
    API->>Kafka: Produce -> movie-events (key="u<id>", acks="all")
    API-->>Browser: 202 Accepted {event_id}
    Kafka->>Spark: Poll micro-batch (trigger = 2s)
    Note over Spark: update_affinity (decay 0.9, +1)<br/>score_candidates (+0.5 ALS cosine)<br/>Cập nhật State + HDFS Checkpoint
    Spark->>Kafka: Produce -> recommendations {user_id, movie_ids, top_genres, source_ts}
    Spark->>Kafka: Produce -> stream-metrics {batch_id, batch_duration_ms, ...}
    Kafka->>API: RecommendationConsumer đọc message
    Note over API: Tính latency_ms = now_ms - source_ts<br/>Upsert bảng recommendations trong PG
    API->>Kafka: Commit offset thủ công (at-least-once)
    API-->>Browser: SSE event đẩy danh sách Top 10 mới
```

### 1.4. Hạ tầng triển khai (Slide vs. Triển khai thực tế)

| Tầng | Thành phần | Địa chỉ / Port | Vai trò |
|---|---|---|---|
| **Web & App** *(Slide ghi chạy trên Mac lúc dev; hiện chạy trên `etechs-sit-server` và mở public qua Cloudflare Tunnel `bigflix.accesswear.me`)* | Next.js 15, FastAPI, PostgreSQL 16 (Docker Compose) | `127.0.0.1:3000`, `:8000`, `:54329` -> Tailscale Serve `:8443` -> Cloudflare Tunnel | Phục vụ giao diện người dùng, API REST/SSE, lưu dữ liệu giao dịch & giám sát |
| **Cụm điều phối & Hàng đợi** (`kvm-host`, 3 VM) | `zk-node1..3` (ZooKeeper 3.9.6 + Kafka 3.6.1 trong Docker, heap 384–512 MB) | `192.168.100.31`, `.32`, `.33` (`:2181`, `:9092`) | Quorum điều phối cụm & message broker phân tán có nhân bản 3 bản sao |
| **Cụm lưu trữ & Tính toán** (`kvm-host`, 3 VM) | `hadoop-master` (`.168`), `hadoop-slave1` (`.193`), `hadoop-slave2` (`.172`) | HDFS `:9870/:9000`, Spark Master `:8080/:7077`, Driver `:4040`, Workers `:8081` | Lưu trữ phân tán HDFS, huấn luyện ALS & xử lý luồng Spark Standalone (4 cores, 3.6 GB RAM worker) |

> [!NOTE]
> **Mạng kết nối:** Máy chạy web (`etechs-sit-server` hoặc Mac) nối tới mạng nội bộ VM `192.168.100.0/24` trên `kvm-host` thông qua **Tailscale Subnet Router** (`kvm-host` quảng bá `192.168.100.0/24`).

---

## 2. Dữ liệu MovieLens 25M, HDFS & Parquet

### 2.1. Quy trình lọc dữ liệu và lý do kỹ thuật
- **Dữ liệu gốc:** MovieLens 25M gồm **25.000.095** lượt đánh giá.
- **Lọc nhiễu & chống OOM (`train_als.py`):**
  - Giữ người dùng có ít nhất `min_user_ratings = 20` lượt đánh giá -> **133.891 người dùng**.
  - Giữ phim có ít nhất `min_movie_ratings = 50` lượt đánh giá -> **10.326 phim**.
  - **Kỹ thuật viết code chuẩn Big Data:** dùng `left_semi` join (`ratings.join(users, 'userId', 'left_semi')`) thay vì `.collect()` danh sách user về Driver -> tránh tràn RAM Driver.
  - Chia tập dữ liệu theo tỷ lệ **90% / 10%** (`randomSplit([0.9, 0.1], seed=23)`): **21.383.431** dòng huấn luyện (`train`) và **2.379.315** dòng kiểm thử (`test`).
  - **Catalog web:** chọn **5.000 phim** phổ biến/tiêu biểu nhất (`catalog.csv`) để hiển thị và chấm điểm realtime nhanh gọn trên RAM.

### 2.2. Tại sao dùng HDFS và định dạng Parquet?
- **HDFS (Hadoop Distributed File System):**
  - Kiến trúc **Master/Slave**: 1 **NameNode** quản lý metadata (cây thư mục, ánh xạ file -> block -> DataNode) và 2 **DataNode** lưu dữ liệu vật lý theo từng block (mặc định 128 MB) có nhân bản (replication).
  - Trong BigFlix, HDFS chứa 4 nhóm dữ liệu quan trọng:
    1. `/movielens/ratings.parquet` (~160,6 MB) — dữ liệu đánh giá để train ALS.
    2. `/movielens/catalog.csv` — 5.000 phim catalog.
    3. `/movielens/similar_items.parquet` & `/movielens/model/als` — đầu ra mô hình ALS.
    4. `/movielens/checkpoints/recs` & `/movielens/checkpoints/als` — checkpoint chống mất trạng thái.
- **Tại sao chọn Apache Parquet thay vì CSV?**
  1. **Lưu trữ theo cột (Columnar Storage):** Truy vấn chỉ đọc đúng 3 cột `userId`, `movieId`, `rating` (projection pushdown), bỏ qua cột thừa như `timestamp`.
  2. **Nén hiệu quả cao:** Dữ liệu cùng cột có kiểu giống nhau nên nén Snappy/Gzip cực gọn (từ hàng trăm MB CSV xuống còn 160,6 MB Parquet).
  3. **Lưu sẵn Schema & kiểu dữ liệu:** Không mất CPU parse chuỗi ký tự thành `int`/`float` như CSV, tốc độ đọc vào Spark nhanh hơn nhiều lần.

---

## 3. Lý thuyết Mô hình Gợi ý (Offline ALS + Online Hybrid)

### 3.1. Huấn luyện Offline: ALS (Alternating Least Squares) trên Spark MLlib

#### Bản chất toán học (Matrix Factorization — Phân rã ma trận)
Giả sử có $m$ người dùng và $n$ bộ phim. Ma trận đánh giá $R \in \mathbb{R}^{m \times n}$ cực kỳ thưa (hầu hết người dùng chỉ đánh giá vài chục trên hàng chục nghìn phim).

**Ý tưởng:** Biểu diễn mỗi người dùng $u$ bằng một vector ẩn $\mathbf{u}_u \in \mathbb{R}^k$ và mỗi phim $i$ bằng một vector ẩn $\mathbf{v}_i \in \mathbb{R}^k$ (với $k = \text{rank} = 12$ là số chiều đặc trưng ẩn — latent factors, chẳng hạn mức độ hành động, tâm lý, cổ điển, kỹ xảo...). Điểm dự đoán là tích vô hướng:

$$\hat{r}_{ui} = \mathbf{u}_u^T \mathbf{v}_i$$

#### Hàm mục tiêu (Regularized Squared Error)
Ta tìm $U$ và $V$ sao cho tối thiểu hóa sai số trên tập các đánh giá đã biết $\Omega$, cộng thêm thành phần chính quy hóa $L_2$ (regularization) để chống overfitting:

$$\min_{U, V} \sum_{(u, i) \in \Omega} \left(r_{ui} - \mathbf{u}_u^T \mathbf{v}_i\right)^2 + \lambda \left(\sum_u n_u \|\mathbf{u}_u\|_2^2 + \sum_i n_i \|\mathbf{v}_i\|_2^2\right)$$

Trong đó $\lambda = \text{regParam} = 0.1$, còn $n_u, n_i$ là số lượt đánh giá của user $u$ và phim $i$ (weighted-$\lambda$-regularization theo bài báo kinh điển của Zhou et al., 2008).

#### Tại sao phải dùng "Alternating" Least Squares trên Spark?
- Vì $\mathbf{u}_u^T \mathbf{v}_i$ chứa tích hai ẩn số nên hàm mục tiêu **không lồi (non-convex)** theo đồng thời $(U, V)$, không thể giải trực tiếp một lần.
- **Mẹo của ALS:**
  1. **Cố định $V$**, bài toán tối ưu theo từng $\mathbf{u}_u$ tách rời thành $m$ bài toán hồi quy tuyến tính lồi (Ridge Regression) **độc lập hoàn toàn nhau** -> Spark chia cho các worker tính song song!
  2. **Cố định $U$**, bài toán tối ưu theo từng $\mathbf{v}_i$ tách rời thành $n$ bài toán lồi độc lập -> tiếp tục tính song song!
  3. Lặp lại luân phiên (`maxIter = 8` vòng) cho tới khi hội tụ.

#### Các tham số kỹ thuật quan trọng trong `train_als.py`
| Tham số / Cấu hình | Giá trị | Lý do dùng trong dự án |
|---|---|---|
| `implicitPrefs=False` | Explicit ratings | Dữ liệu MovieLens là điểm đánh giá tường minh (0.5–5.0 sao) |
| `nonnegative=True` | Không âm | Giữ vector ẩn không âm, dễ diễn giải và giúp cosine similarity nằm trong $[0, 1]$ |
| `coldStartStrategy='drop'` | Bỏ NaN khi đánh giá | Tránh lỗi `RMSE = NaN` nếu tập test có user/movie không xuất hiện ở tập train |
| `setCheckpointInterval(2)` | Checkpoint mỗi 2 vòng | Cắt ngắn đồ thị phụ thuộc (RDD lineage) sau mỗi 2 vòng lặp -> tránh `StackOverflowError` và tràn bộ nhớ trên worker |
| `StorageLevel.MEMORY_AND_DISK` | Lưu RAM + tràn ra đĩa | Tránh crash OOM khi RAM mỗi worker chỉ có 1–1.8 GB |
| `numUserBlocks=8`, `numItemBlocks=8` | Chia khối ma trận | Giảm kích thước shuffle mỗi task cho vừa cụm nhỏ |

#### Đánh giá bằng RMSE & trích xuất độ tương tự phim
- **RMSE (Root Mean Squared Error):**
  $$\text{RMSE} = \sqrt{\frac{1}{|\Omega_{\text{test}}|} \sum_{(u,i) \in \Omega_{\text{test}}} \left(r_{ui} - \hat{r}_{ui}\right)^2}$$
  - Baseline (dự đoán bằng trung bình): `1.0607`
  - Mô hình ALS (`rank = 12`): **`0.8151`** (giảm **23,2%** sai số, huấn luyện trong **78,5 giây** trên 2 worker).
- **Tính Item-Item Cosine Similarity:** Chuẩn hóa $L_2$ từng vector phim $\hat{\mathbf{v}}_i = \frac{\mathbf{v}_i}{\|\mathbf{v}_i\|_2}$ cho 5.000 phim trong catalog, rồi tính tích vô hướng $\cos(\mathbf{v}_i, \mathbf{v}_j) = \hat{\mathbf{v}}_i \cdot \hat{\mathbf{v}}_j$. Mỗi phim giữ lại **Top 20 phim tương tự nhất** lưu ra `similar_items.parquet`.

---

### 3.2. Gợi ý Thời gian thực: Bộ chấm điểm lai (`recommender_core.py`)

Mỗi khi người dùng bấm xem một bộ phim $m_{\text{vừa xem}}$ thuộc tập thể loại $G_{\text{vừa xem}}$, Spark Streaming cập nhật trạng thái riêng của người dùng đó theo 3 bước:

#### Bước 1 — Cập nhật vector sở thích thể loại theo suy giảm hàm mũ (`update_affinity`)
$$a_t(g) = 0.9 \cdot a_{t-1}(g) + \mathbb{1}\left[g \in G_{\text{vừa xem}}\right]$$

- **Ý nghĩa lý thuyết:** Đây là dạng **Exponential Decay (suy giảm theo thời gian)**. Toàn bộ thể loại cũ bị nhân với `decay = 0.9` trước khi cộng `+1.0` cho các thể loại của phim vừa xem.
- **Tác dụng thực tế:** Phim xem càng gần hiện tại có trọng số càng lớn ($1, 0.9, 0.81, 0.729, \dots$). Khi người dùng đổi gu (ví dụ từ *Action* sang *Horror* hoặc *Adventure*), bảng gợi ý xoay trục ngay lập tức mà không bị lịch sử cũ níu kéo.
- Danh sách lịch sử phim đã xem `watched` được giữ theo cửa sổ trượt tối đa **200 phim gần nhất** (`watched[-200:]`).

#### Bước 2 — Tính điểm cho từng phim ứng viên (`score_candidates`)
Với mỗi phim ứng viên $m$ trong catalog 5.000 phim mà $m \notin W$ (chưa xem):

$$\text{Score}(m) = \underbrace{\frac{\sum_{g \in G_m} a(g)}{\sqrt{\max(1, |G_m|)}}}_{\text{(1) Độ hợp thể loại}} + \underbrace{0.05 \cdot \text{avg\_rating}(m)}_{\text{(2) Chất lượng nền}} + \underbrace{0.5 \cdot \sum_{w \in W} \text{cosine}_{\text{ALS}}(w, m)}_{\text{(3) Độ giống cộng tác từ ALS}}$$

- **Tại sao thành phần (1) chia cho $\sqrt{|G_m|}$?**
  - Nếu **không chia**: phim gắn nhiều nhãn (vd: 5–6 thể loại) sẽ luôn có tổng điểm lớn áp đảo phim thuần 1 thể loại (vd: chỉ có *Horror*).
  - Nếu **chia cho $|G_m|$** (trung bình cộng): lại phạt quá nặng phim 2–3 thể loại rất khớp gu.
  - Chia cho $\sqrt{|G_m|}$ chính là **chuẩn hóa $L_2$ (Cosine normalization)** cho vector nhị phân thể loại của phim — cân bằng chuẩn mực trong truy hồi thông tin.
- **Thành phần (2) `0.05 * avg_rating`:** Trọng số nhỏ giúp ưu tiên phim hay hơn khi độ hợp thể loại gần bằng nhau, nhưng không lấn át sở thích cá nhân.
- **Thành phần (3) `0.5 * sum(cosine)`:** Mang trí tuệ của **ALS offline (21,3 triệu rating)** vào luồng online — nếu phim $m$ nằm trong top 20 phim giống với các phim user đã xem, nó được cộng thưởng tương ứng.

#### Bước 3 — Xếp hạng và chọn Top 10
- Sắp xếp theo bộ khóa `(-score, -n_ratings, movieId)`: ưu tiên điểm cao nhất; nếu hòa điểm thì ưu tiên phim có nhiều lượt đánh giá hơn (độ tin cậy cao hơn), đảm bảo kết quả ổn định (deterministic).
- Lấy **Top 10** phim ghi vào Kafka topic `recommendations`.

---

## 4. Apache Kafka, ZooKeeper và Spark Structured Streaming

### 4.1. Apache Kafka — Hệ thống hàng đợi sự kiện phân tán

#### Thiết kế Topic & Partition
| Topic | Số Partition | Replication Factor (RF) | Key | Vai trò |
|---|---:|---:|---|---|
| `movie-events` | 3 | 3 | `u<user_id>` | Nhận sự kiện xem phim từ FastAPI |
| `recommendations` | 3 | 3 | `u<user_id>` | Nhận Top 10 gợi ý từ Spark trả về FastAPI |
| `stream-metrics` | 1 | 3 | `progress` | Số liệu hiệu năng từng micro-batch cho Dashboard |

#### 4 khái niệm cốt lõi cần nắm chắc khi bảo vệ
1. **Partitioning & Ordering (Key theo `u<id>`):**
   - Kafka chỉ đảm bảo thứ tự **bên trong cùng một partition**, không đảm bảo thứ tự giữa các partition khác nhau.
   - Nhờ đặt key = `u<user_id>`, hàm băm `hash(key) % 3` đảm bảo **mọi lượt xem của cùng 1 người dùng luôn rơi vào đúng 1 partition** -> giữ tuyệt đối thứ tự thời gian để phép suy giảm $0.9$ tính chính xác.
2. **Replication & ISR (In-Sync Replicas):**
   - Mỗi partition có 1 **Leader** (xử lý mọi lệnh đọc/ghi) và 2 **Follower** (nhân bản log từ Leader). Tập các bản sao đang theo kịp Leader gọi là **ISR**.
3. **Độ bền ghi (`acks='all'` + `min.insync.replicas = 2`):**
   - Trong `kafka_io.py`, Producer cấu hình `acks='all'` (chờ toàn bộ ISR xác nhận ghi xong).
   - Với `RF = 3` và `min.insync.replicas = 2`:
     - **Chết 1 broker:** ISR còn 2 bản sao ($\ge 2$) -> hệ thống **vẫn ghi và đọc bình thường**, không mất dữ liệu (zero data loss).
     - **Chết 2 broker:** ISR chỉ còn 1 ($< 2$) -> Kafka từ chối ghi mới để bảo vệ tính nhất quán (nhưng BigFlix Backend vẫn lưu được lượt xem vào PostgreSQL nhờ cơ chế *graceful degradation* trong `events.py`).
4. **Consumer Group & At-least-once Delivery:**
   - `RecommendationConsumer` (`group_id='bigflix-be'`) tắt auto-commit (`enable_auto_commit=False`), chỉ gọi `await client.commit()` **sau khi** đã xử lý xong và upsert vào PostgreSQL. Nếu backend sập giữa chừng trước khi commit, khi bật lại nó đọc lại message đó -> đảm bảo **không bỏ sót** (At-least-once).

### 4.2. Apache ZooKeeper — Điều phối cụm phân tán

- **Bản chất:** Hệ thống lưu trữ phân tán dạng cây (znode) dùng giao thức đồng thuận **ZAB (ZooKeeper Atomic Broadcast)** để đảm bảo nhất quán mạnh (strong consistency) cho cấu hình/trạng thái cụm.
- **Quorum (Đa số):** Để hoạt động và bầu Leader, cụm $N$ node cần tối thiểu $\lfloor N/2 \rfloor + 1$ node sống.
  - Với **$N = 3$**: Quorum = **2**, chịu chết tối đa **1 node**.
  - *Tại sao không dùng 2 hoặc 4 node?* 2 node cần quorum = 2 (chết 1 là sập cả cụm — tệ hơn 1 node!). 4 node cần quorum = 3 (cũng chỉ chịu chết tối đa 1 node giống 3 node nhưng tốn tài nguyên hơn). Vì vậy cụm ZooKeeper luôn có số lẻ (3, 5, 7).
- **Vai trò trong BigFlix (Kafka 3.6 chế độ ZK):**
  1. Lưu metadata cụm dưới namespace chroot `/kafka` (cô lập với dữ liệu khác).
  2. Theo dõi broker sống qua **Ephemeral znodes** (`/kafka/brokers/ids/<id>`): broker mất kết nối hết session timeout -> znode tự biến mất.
  3. **Bầu Kafka Controller** (`/kafka/controller`): chỉ 1 broker làm Controller phụ trách điều phối bầu lại Partition Leader khi có broker chết. Nếu chính Controller chết, các broker khác qua ZooKeeper lập tức bầu Controller mới.

### 4.3. Apache Spark Structured Streaming

- **Mô hình Micro-batch:** Thay vì xử lý từng record rời rạc, Spark gom dữ liệu theo chu kỳ `trigger(processingTime='2 seconds')` thành từng DataFrame nhỏ (micro-batch) và chạy song song trên các Executor.
- **Stateful Processing với `applyInPandasWithState` (`recommender_stream.py`):**
  - Nhóm dòng sự kiện theo `user_id` (`events.groupBy('user_id')`), lưu trạng thái `[affinity, watched]` của từng user vào **Spark State Store** giữa các micro-batch.
  - `outputMode='update'`: chỉ xuất kết quả cho các user có sự kiện mới trong batch đó.
  - **Timeout 24 giờ (`GroupStateTimeout.ProcessingTimeTimeout`):** Nếu user không hoạt động 24 giờ, `state.hasTimedOut` kích hoạt `state.remove()` để giải phóng bộ nhớ, tránh State Store phình vô hạn.
- **Broadcast Variables (`candidates_bc`, `similar_bc`):**
  - Danh mục 5.000 phim và bảng top-20 similar items được gửi (broadcast) 1 lần duy nhất xuống bộ nhớ các Worker -> mỗi micro-batch tra cứu trực tiếp trong RAM, không cần đọc lại HDFS hay shuffle join.
- **Tối ưu cực quan trọng (`spark.sql.shuffle.partitions = 4`):**
  - Mặc định Spark đặt `200` shuffle partitions. Trên cụm 4 cores với mỗi batch chỉ vài chục sự kiện, 200 partitions tạo ra 200 task nhỏ và 200 file state store -> overhead lập lịch đẩy thời gian batch lên **~17 giây**.
  - Giảm xuống **4 partitions** (khớp đúng 4 executor cores: 2 worker × 2 cores) rút ngắn thời lượng micro-batch xuống chỉ còn **1,2 – 2,8 giây**!
- **Checkpointing trên HDFS (`hdfs://hadoop-master:9000/movielens/checkpoints/recs`):**
  - Ghi lại Kafka offset đã xử lý + trạng thái State Store theo từng batch -> nếu Spark Driver bị tắt và chạy lại, job nối tiếp đúng vị trí cũ mà không mất sở thích người dùng.
- **Thu thập số liệu bằng `StreamingQueryListener` (`metrics_listener.py`):**
  - Hook `onQueryProgress` chạy sau mỗi micro-batch để đẩy JSON (`batch_id`, `num_input_rows`, `input_rows_per_sec`, `processed_rows_per_sec`, `batch_duration_ms`, `state_rows`) vào Kafka topic `stream-metrics`.

---

## 5. Ứng dụng Web 3 lớp, SSE & Cơ chế Giám sát Dashboard

### 5.1. Kiến trúc 3 lớp
1. **Lớp trình bày (Next.js 15 + TypeScript + Recharts):**
   - Giao diện duyệt phim kiểu Netflix, thanh tìm kiếm/thể loại, hàng **"Đề xuất cho bạn"** cập nhật trực tiếp qua SSE.
   - Trang quản trị `/dashboard` vẽ sơ đồ động (mỗi lượt xem thật tạo 1 hạt chạy xuyên pipeline), trạng thái 13 node và biểu đồ hiệu năng thật.
2. **Lớp nghiệp vụ (FastAPI — Python Async):**
   - Xác thực **JWT** (mật khẩu băm bằng **Argon2** trong `seed.py`), phân quyền admin cho nhóm `/api/ops/*`.
   - `EventProducer`: gửi sự kiện vào Kafka bất đồng bộ (`aiokafka`), có exponential backoff tự kết nối lại.
   - `RecommendationConsumer` & `StreamMetricsConsumer`: chạy nền trong vòng đời app để nhận kết quả từ Kafka, đẩy vào `Hub`/`Pipeline` và phát tới mọi trình duyệt đang mở qua SSE.
3. **Lớp dữ liệu (PostgreSQL 16 + Alembic):**
   - Lưu bảng `users`, `movies`, `genres`, `movie_genres`, `similar_items`, `events`, `recommendations`, `pipeline_metrics`.
   - Quản lý schema migration chặt chẽ bằng Alembic; bộ kiểm thử gồm **112 test backend (`pytest`)** và **97 test frontend (`vitest`)**.

### 5.2. Tại sao dùng SSE (Server-Sent Events) thay vì Polling hay WebSocket?
| Tiêu chí | HTTP Polling | WebSocket | **SSE (BigFlix chọn)** |
|---|---|---|---|
| Chiều dữ liệu | Client hỏi liên tục | 2 chiều song công | **1 chiều (Server -> Client)** |
| Phù hợp bài toán | Tốn request rỗng, trễ cao | Dư thừa độ phức tạp (client đã gửi event qua REST `POST /api/events`) | **Khớp hoàn toàn** nhu cầu đẩy gợi ý & telemetry |
| Tự động kết nối lại | Tự code | Tự code | **Tích hợp sẵn trong trình duyệt (`EventSource`)** |
| Đi qua Proxy/Cloudflare | Dễ | Cần cấu hình Upgrade header | **Chạy trên HTTP thuần**, chỉ cần `X-Accel-Buffering: no` và `: keepalive` mỗi 15s |

### 5.3. Cách đo sức khỏe 13 node & độ trễ thật (`ops_health.py` & `pipeline.py`)
- **Health Probe mỗi 3 giây (song song bằng `asyncio.gather`, timeout 3s/node):**
  - **ZooKeeper (3 node):** mở TCP socket tới port `2181`, gửi lệnh 4 ký tự **`mntr`** -> đọc trực tiếp `zk_server_state` (`leader`/`follower`), `zk_num_alive_connections`, `zk_avg_latency`.
  - **Kafka (3 broker):** dùng `AIOKafkaAdminClient` lấy cluster metadata (`controller_id`, `brokers`, `topics`, `isr`) + TCP probe `:9092`.
  - **Spark (1 master + 2 workers):** gọi API JSON của Spark Master (`:8080/json/`), Spark Driver (`:4040/api/v1/applications`) và TCP probe cổng `:8081` trên từng worker -> phát hiện worker chết gần như tức thì (trạng thái `degraded` nếu Master chưa hết heartbeat timeout 60s nhưng cổng TCP đã sập).
  - **HDFS (1 NameNode + 2 DataNodes):** gọi NameNode JMX HTTP API (`:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeInfo`) lấy `LiveNodes`, dung lượng đã dùng/tổng, số file & block.
  - **PostgreSQL (1 node):** kiểm tra kết nối DB (`SELECT 1`).
  - **Trạng thái tổng (`overall`):** `ok` (13/13 `up`), `degraded` (có node chết nhưng mọi hệ thống vẫn còn node sống), `down` (cả một hệ thống mất toàn bộ node).
- **Cách tính độ trễ End-to-End (`pipeline.py`):**
  - FastAPI gắn `source_ts` lúc nhận `POST /api/events`.
  - Spark truyền nguyên `source_ts` vào bản ghi đầu ra trên topic `recommendations`.
  - Khi FastAPI nhận lại bản ghi gợi ý, nó tính:
    $$\text{latency\_ms} = \text{now\_ms} - \text{source\_ts}$$
  - Lưu 500 mẫu gần nhất vào ring buffer (`deque(maxlen=500)`) rồi tính **`p50`** (trung vị — trải nghiệm điển hình) và **`p95`** (phân vị 95 — phản ánh độ trễ đuôi/cold-start).

---

## 6. Kết quả thực nghiệm & Kiểm thử chịu lỗi

### 6.1. Hiệu năng đo được (Slide & Kiểm chứng trực tiếp trên `bigflix.accesswear.me`)
- **Huấn luyện ALS offline:** RMSE **`0.8151`** (giảm 23,2% so với baseline `1.0607`), thời gian train **78,5 giây**.
- **Độ trễ End-to-End:**
  - Khi ổn định (warm-up): **`p50 = 2,2 – 3,3 giây`**, micro-batch Spark **`1,2 – 2,8 giây`**.
  - Lưu ý hiện tượng **Cold-start:** 1–3 batch đầu tiên ngay sau khi khởi động Spark Streaming có thể tốn ~18–25 giây (do JVM JIT warm-up, kết nối Kafka lần đầu và khởi tạo State Store/checkpoint trên HDFS), nên kéo `p95` tạm thời lên cao; các batch sau ổn định quanh ~1,8 giây.
- **Tải thực tế khi bấm liên tiếp 20 phim (45 sự kiện):**
  - Tổng task trên 2 Spark Executor tăng từ 7 -> **142 tasks** (chia đều `77` / `65`), RAM executor dùng ~`1,1 / 434,4 MB`, Consumer lag của `bigflix-be` luôn bằng **`0`**.

### 6.2. Kiểm thử chịu lỗi (Fault Tolerance / Failover)
- **Kịch bản tắt Broker 2 (`kafka-broker-2`, đang giữ vai trò Controller):**
  1. Tắt broker -> ZooKeeper phát hiện mất session, tự bầu **Controller mới** trong 2 broker còn lại; các partition do Broker 2 làm leader tự bầu leader mới từ ISR.
  2. Vì `RF = 3`, vẫn còn **2 bản sao trong ISR** ($\ge \text{min.insync.replicas} = 2$) -> ứng dụng vẫn **ghi lượt xem và đọc gợi ý liên tục không gián đoạn**.
  3. Dashboard chuyển trạng thái tổng từ `ok` sang **`degraded`** sau ~9 giây và tô đỏ node chết.
  4. Khi bật lại broker -> tự đồng bộ bù dữ liệu (catch-up), gia nhập lại ISR (`[1,2,3]`), dashboard trở về `ok`.

---

## 7. Bộ câu hỏi phản biện & Trả lời nhanh khi bảo vệ đồ án

> [!TIP]
> Dưới đây là các câu hỏi giảng viên môn Big Data thường hỏi nhất cho đề tài này, kèm hướng trả lời ngắn gọn, đúng trọng tâm lý thuyết và sát code.

1. **Tại sao cần vừa có ALS (offline) vừa có Spark Streaming (online)? Sao không chạy ALS realtime luôn?**
   - ALS là thuật toán phân rã ma trận toàn cục trên 21,3 triệu dòng, tốn ~78,5 giây mỗi lần train — không thể chạy lại sau từng cú click. Vì vậy ta chạy ALS offline định kỳ để lấy ma trận tương tự phim (`similar_items.parquet`), rồi broadcast xuống Spark Streaming để kết hợp với vector thể loại cập nhật tức thời theo từng cú click -> vừa sâu (collaborative) vừa nhanh (~2–3 giây).

2. **Tại sao trong công thức tính điểm lại chia tổng điểm thể loại cho $\sqrt{|G|}$ và nhân hệ số $0.9$?**
   - Nhân $0.9$ là **suy giảm hàm mũ (exponential decay)** giúp phim vừa xem có trọng số cao hơn phim xem lâu rồi, người dùng đổi gu là gợi ý đổi theo ngay.
   - Chia cho $\sqrt{|G|}$ là chuẩn hóa $L_2$ giúp phim gắn nhiều nhãn thể loại không tự động ăn gian điểm so với phim thuần 1 thể loại.

3. **Tại sao phải đặt Kafka key là `u<user_id>`? Bỏ key đi có sao không?**
   - Nếu bỏ key, Kafka phân phối round-robin/sticky sang cả 3 partition -> 2 lượt xem liên tiếp của cùng 1 user có thể xử lý ngược thứ tự -> làm sai kết quả suy giảm $0.9$ và trạng thái `watched`. Đặt key `u<id>` ép mọi event của 1 user vào đúng 1 partition để bảo toàn thứ tự.

4. **Giải thích `RF = 3` và `min.insync.replicas = 2`. Tắt 1 broker vs tắt 2 broker khác nhau thế nào?**
   - Với `acks='all'`, tắt **1 broker** còn 2 ISR ($\ge 2$) -> hệ thống vẫn ghi/đọc bình thường, không mất dữ liệu. Tắt **2 broker** chỉ còn 1 ISR ($< 2$) -> Kafka từ chối ghi mới để tránh nguy cơ mất dữ liệu nếu broker cuối cũng chết (ưu tiên Consistency & Durability); lúc đó BigFlix Backend vẫn lưu được vào PostgreSQL nên web không sập.

5. **Tại sao cụm ZooKeeper dùng 3 node chứ không dùng 2 hay 4 node?**
   - ZooKeeper cần đa số phiếu (quorum $= \lfloor N/2 \rfloor + 1$). 3 node cần 2 (chịu lỗi 1 node). 2 node cần 2 (chịu lỗi 0 node). 4 node cần 3 (vẫn chỉ chịu lỗi 1 node như 3 node nhưng tốn tài nguyên gấp rưỡi).

6. **Vì sao đổi `spark.sql.shuffle.partitions` từ mặc định 200 xuống 4 lại giảm thời gian batch từ ~17s xuống ~2s?**
   - Mỗi micro-batch chỉ có vài đến vài chục sự kiện trên cụm 4 cores. Với 200 partitions, Spark phải lập lịch 200 task shuffle và đọc/ghi 200 phân vùng State Store trên HDFS, phần lớn thời gian bị lãng phí vào overhead. Đặt bằng `4` (khớp số core) giúp 1 làn xử lý gọn trong 1–2 giây.

7. **Tại sao phải lưu Checkpoint của Spark Streaming lên HDFS thay vì đĩa cục bộ (local disk)?**
   - Nếu lưu trên đĩa cục bộ của một máy ảo, khi máy đó hỏng hoặc chạy driver trên máy khác sẽ mất toàn bộ offset Kafka và trạng thái người dùng. Lưu trên HDFS đảm bảo lưu trữ phân tán có nhân bản và mọi worker đều truy cập thống nhất.

8. **Tại sao dùng Parquet thay vì CSV? Và tại sao có `setCheckpointInterval(2)` khi train ALS?**
   - Parquet lưu theo cột, nén gọn (~160,6 MB cho 25M dòng), có sẵn schema và đọc chỉ những cột cần dùng nhanh hơn CSV nhiều lần.
   - ALS lặp nhiều vòng làm đồ thị phụ thuộc (RDD lineage) phình rất dài; checkpoint mỗi 2 vòng giúp cắt đứt lineage cũ, tránh `StackOverflowError` và tràn bộ nhớ executor.

9. **Độ trễ `p50` và `p95` trên Dashboard có ý nghĩa gì và được đo như thế nào?**
   - Đo thật từ lúc Backend nhận `POST /api/events` (`source_ts`) đến lúc Backend nhận lại gợi ý từ Kafka (`now_ms - source_ts`). `p50` là độ trễ trung vị (50% yêu cầu nhanh hơn mức này, ~2–3s); `p95` là độ trễ đuôi (95% nhanh hơn mức này), giúp phát hiện các đợt nghẽn hoặc cold-start.

10. **Nếu mở rộng lên production thật, nhóm sẽ cải tiến gì?**
    - Thay **ZooKeeper bằng KRaft** (Kafka Raft, loại bỏ thành phần phụ thuộc riêng cho metadata).
    - Bổ sung đặc trưng nội dung (diễn viên, đạo diễn, tóm tắt phim bằng embedding) để giải quyết tốt hơn bài toán **Cold-start** cho phim mới.
    - Mở rộng số Spark Worker và thiết kế **A/B Testing** (CTR, thời lượng xem) trên người dùng thật thay vì chỉ đánh giá offline bằng RMSE.
