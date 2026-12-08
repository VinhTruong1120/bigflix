// Hand-written API types, including the approved Dashboard v2 contract.
export interface Movie { id:number; title:string; year:number|null; genres:string[]; tmdb_id:number|null; poster_url:string|null; avg_rating:number; n_ratings:number }
export interface Recs { items:Movie[]; top_genres:{genre:string;score:number}[]; source:'stream'|'popular'; updated_at:string|null }
export interface User {id:number;username:string;is_admin:boolean}
export interface Credentials {username:string;password:string}
export interface Login {access_token:string;token_type:'bearer'}
export interface Catalog {items:Movie[];total:number}
export interface Genre {name:string;count:number}
export interface KafkaStatus {reachable:boolean;brokers:{id:number;host:string;port:number;is_controller:boolean;leader_partitions:number}[];topics:{name:string;partitions:{id:number;leader:number;replicas:number[];isr:number[]}[]}[]}
export interface ZkStatus {reachable:boolean;nodes:{host:string;mode:string;connections:number;avg_latency_ms:number}[]}
export interface SparkStatus {reachable:boolean;status:string;workers:{host:string;state:string;cores:number;memory_mb:number}[];apps:{name:string;state:string;cores:number}[]}
export interface Metrics {als:{rmse:number;rank:number;n_users:number;n_movies:number;n_train:number;train_seconds:number};events:{total:number;per_minute:{ts:string;count:number}[]};genre_distribution:{genre:string;count:number}[]}
export interface WatchEvent {ts:string;user_id:number;movie_id:number;title:string;partition:number|null;offset:number|null}
export interface Endpoints {'/api/me':User;'/api/genres':Genre[];'/api/recommendations':Recs;'/api/ops/kafka':KafkaStatus;'/api/ops/zookeeper':ZkStatus;'/api/ops/spark':SparkStatus;'/api/ops/metrics':Metrics}

export type Stamp = number|string;
export type NodeState = 'up'|'down'|'degraded';
export type Overall = 'ok'|'degraded'|'down';
export interface HealthNode {id:string;system:'zookeeper'|'kafka'|'spark'|'hdfs'|'postgres';role:string;host:string;status:NodeState;detail:Record<string,unknown>|string}
export interface HealthChange {id:string;from:NodeState;to:NodeState}
export interface Health {ts:Stamp;overall:Overall;nodes:HealthNode[]}
export interface HealthEvent {ts:Stamp;changes:HealthChange[];nodes:HealthNode[]}
export interface PipelineWatch {ts:Stamp;user_id:string|number;movie_id:number;title:string;partition:number|null;offset:number|null}
export interface PipelineRec {ts:Stamp;user_id:string|number;source_ts:Stamp;latency_ms:number;top_genres:{genre:string;score:number}[];movie_ids:number[]}
export interface Batch {ts:Stamp;batch_id:number;num_input_rows:number;input_rows_per_sec:number;processed_rows_per_sec:number;batch_duration_ms:number;state_rows:number}
export interface Batches {running:boolean;last_seen_ts:Stamp|null;items:Batch[]}
export interface Latency {count:number;p50_ms:number|null;p95_ms:number|null;max_ms:number|null;samples:{ts:Stamp;latency_ms:number}[]}
export interface Offsets {ts:Stamp;topics:Record<string,{partition:number;end_offset:number}[]>;groups:{group:string;lag:number}[]}
export interface Hdfs {reachable:boolean;namenode:{state:string;used_bytes:number;capacity_bytes:number;files:number;blocks:number}|null;datanodes:{host:string;state:string;used_bytes:number;capacity_bytes:number}[]}
export interface SparkStatus {driver_reachable?:boolean;app_uptime_s?:number|null;executors?:{id:string;host:string;active_tasks:number;completed_tasks:number;memory_used_mb:number;memory_total_mb:number;gc_ms:number}[]}
export interface Endpoints {'/api/ops/health':Health;'/api/ops/hdfs':Hdfs;'/api/ops/kafka/offsets':Offsets;'/api/ops/stream/batches':Batches;'/api/ops/latency':Latency}
