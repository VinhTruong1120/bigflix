from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field


class Broker(BaseModel):
    id: int
    host: str
    port: int
    is_controller: bool
    leader_partitions: int


class Partition(BaseModel):
    id: int
    leader: int
    replicas: list[int]
    isr: list[int]


class Topic(BaseModel):
    name: str
    partitions: list[Partition]


class Kafka(BaseModel):
    reachable: bool
    brokers: list[Broker]
    topics: list[Topic]


class ZookeeperNode(BaseModel):
    host: str
    mode: str
    connections: int
    avg_latency_ms: float


class Zookeeper(BaseModel):
    reachable: bool
    nodes: list[ZookeeperNode]


class Worker(BaseModel):
    host: str
    state: str
    cores: int
    memory_mb: int


class SparkApp(BaseModel):
    name: str
    state: str
    cores: int


class Executor(BaseModel):
    id: str
    host: str
    active_tasks: int
    completed_tasks: int
    memory_used_mb: float
    memory_total_mb: float
    gc_ms: int


class Spark(BaseModel):
    reachable: bool
    status: str
    workers: list[Worker]
    apps: list[SparkApp]
    driver_reachable: bool = False
    app_uptime_s: float | None = None
    executors: list[Executor] = Field(default_factory=list)


class ModelBenchmark(BaseModel):
    id: str
    name: str
    rmse: float
    mae: float
    is_primary: bool = False


class ALS(BaseModel):
    rmse: float
    mae: float | None = None
    rank: int
    max_iter: int | None = None
    reg: float | None = None
    n_users: int
    n_movies: int
    n_train: int
    n_test: int | None = None
    train_seconds: float
    benchmarks: list[ModelBenchmark] = Field(default_factory=list)


class MinuteCount(BaseModel):
    ts: datetime
    count: int


class EventMetrics(BaseModel):
    total: int
    per_minute: list[MinuteCount]


class GenreDistribution(BaseModel):
    genre: str
    count: int


class Metrics(BaseModel):
    als: ALS
    events: EventMetrics
    genre_distribution: list[GenreDistribution]


class HealthNode(BaseModel):
    id: str
    system: Literal['zookeeper', 'kafka', 'spark', 'hdfs', 'postgres']
    role: str
    host: str
    status: Literal['up', 'down', 'degraded']
    detail: str = ''


class HealthOut(BaseModel):
    ts: int
    overall: Literal['ok', 'degraded', 'down']
    nodes: list[HealthNode]


class NameNode(BaseModel):
    state: str = 'unreachable'
    used_bytes: int | None = None
    capacity_bytes: int | None = None
    files: int | None = None
    blocks: int | None = None


class DataNode(BaseModel):
    host: str
    state: Literal['up', 'down']
    used_bytes: int | None = None
    capacity_bytes: int | None = None


class HDFS(BaseModel):
    reachable: bool
    namenode: NameNode = Field(default_factory=NameNode)
    datanodes: list[DataNode] = Field(default_factory=list)


class PartitionOffset(BaseModel):
    partition: int
    end_offset: int


class GroupLag(BaseModel):
    group: str
    lag: int | None = None


class Offsets(BaseModel):
    ts: int
    topics: dict[str, list[PartitionOffset]]
    groups: list[GroupLag]


class EngagementTotals(BaseModel):
    users: int
    views: int
    ratings: int
    avg_stars: float
    likes: int
    dislikes: int
    comments: int
    watchlist: int
    payments: int
    revenue_vnd: int


class DayCount(BaseModel):
    day: date
    count: int


class TopMovie(BaseModel):
    id: int
    title: str
    views: int


class GenreViews(BaseModel):
    genre: str
    views: int


class PlanCount(BaseModel):
    plan: str
    users: int


class Engagement(BaseModel):
    totals: EngagementTotals
    views_per_day: list[DayCount]
    top_movies: list[TopMovie]
    top_genres: list[GenreViews]
    plans: list[PlanCount]
