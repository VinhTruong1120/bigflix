from pydantic import BaseModel, ConfigDict, Field


class Batch(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    ts: int = Field(ge=0)
    batch_id: int = Field(ge=0)
    num_input_rows: int = Field(ge=0)
    input_rows_per_sec: float = Field(ge=0)
    processed_rows_per_sec: float = Field(ge=0)
    batch_duration_ms: int = Field(ge=0)
    state_rows: int = Field(ge=0)


class Batches(BaseModel):
    running: bool
    last_seen_ts: int | None
    items: list[Batch]


class LatencySample(BaseModel):
    ts: int
    latency_ms: int


class LatencySummary(BaseModel):
    count: int
    p50_ms: float
    p95_ms: float
    max_ms: int
    samples: list[LatencySample]
