// Hand-written API types, including the approved Dashboard v2 contract.
export interface Movie { id:number; title:string; year:number|null; genres:string[]; tmdb_id:number|null; poster_url:string|null; overview?:string|null; is_free?:boolean; avg_rating:number; n_ratings:number }
export interface Recs { items:Movie[]; top_genres:{genre:string;score:number}[]; source:'stream'|'personalized'|'popular'; updated_at:string|null }
export interface User {id:number;username:string;is_admin:boolean}
export interface Credentials {username:string;password:string}
export interface Login {access_token:string;token_type:'bearer'}
export interface Catalog {items:Movie[];total:number}
export interface Genre {name:string;count:number}
export interface KafkaStatus {reachable:boolean;brokers:{id:number;host:string;port:number;is_controller:boolean;leader_partitions:number}[];topics:{name:string;partitions:{id:number;leader:number;replicas:number[];isr:number[]}[]}[]}
export interface ZkStatus {reachable:boolean;nodes:{host:string;mode:string;connections:number;avg_latency_ms:number}[]}
export interface SparkStatus {reachable:boolean;status:string;workers:{host:string;state:string;cores:number;memory_mb:number}[];apps:{name:string;state:string;cores:number}[]}
export interface ModelBenchmark {id:string;name:string;rmse:number;mae:number;is_primary?:boolean}
export interface Metrics {als:{rmse:number;mae?:number|null;rank:number;max_iter?:number|null;reg?:number|null;n_users:number;n_movies:number;n_train:number;n_test?:number|null;train_seconds:number;benchmarks?:ModelBenchmark[]};events:{total:number;per_minute:{ts:string;count:number}[]};genre_distribution:{genre:string;count:number}[]}
export interface WatchEvent {ts:string;user_id:number;movie_id:number;title:string;partition:number|null;offset:number|null}
export interface Endpoints {'/api/me':User;'/api/genres':Genre[];'/api/recommendations':Recs;'/api/ops/kafka':KafkaStatus;'/api/ops/zookeeper':ZkStatus;'/api/ops/spark':SparkStatus;'/api/ops/metrics':Metrics;'/api/ops/engagement':Engagement}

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

export interface MyState {rating:number|null;reaction:'like'|'dislike'|null;in_watchlist:boolean}
export interface HistoryItem {movie:Movie;last_viewed_at:string;views:number}
export interface Plan {id:string;name:string;price_vnd:number;monthly_plays:number|null;features:string[]}
export interface Subscription {plan:string;plan_name:string;expires_at:string|null;plays_used:number;plays_limit:number|null}
export interface Payment {id:number;plan:string;amount_vnd:number;status:string;card_last4:string;created_at:string}
export interface Stream {embed_url:string;source_url:string;license:string;credit:string}
export interface PlayOut {event_id:number;trailer:{key:string;name:string}|null;stream?:Stream|null;subscription:Subscription}

export interface Comment {id:number;user_id:number;username:string;body:string;created_at:string;mine:boolean;rating?:number|null;reaction?:'like'|'dislike'|null}
export interface CommentPage {items:Comment[];total:number}

export interface Engagement { totals:{users:number;views:number;ratings:number;avg_stars:number;likes:number;dislikes:number;comments:number;watchlist:number;payments:number;revenue_vnd:number};
  views_per_day:{day:string;count:number}[]; top_movies:{id:number;title:string;views:number}[]; top_genres:{genre:string;views:number}[]; plans:{plan:string;users:number}[] }
