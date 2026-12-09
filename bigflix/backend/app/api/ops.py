from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db import get_session
from app.deps import require_admin
from app.schemas.ops import Kafka, Zookeeper, Spark, Metrics, HealthOut, HDFS, Offsets, Engagement
from app.services import ops_kafka, ops_zk, ops_spark, ops_metrics, ops_health, ops_hdfs, ops_offsets, ops_engagement

router = APIRouter(prefix='/ops', tags=['ops'], dependencies=[Depends(require_admin)])


@router.get('/kafka', response_model=Kafka)
async def kafka():
    return await ops_kafka.describe()


@router.get('/zookeeper', response_model=Zookeeper)
async def zookeeper():
    return await ops_zk.status()


@router.get('/spark', response_model=Spark)
async def spark():
    return await ops_spark.status()


@router.get('/metrics', response_model=Metrics)
def metrics(session: Session = Depends(get_session)):
    return ops_metrics.summary(session)


@router.get('/health', response_model=HealthOut)
async def health():
    return await ops_health.probe_all()


@router.get('/hdfs', response_model=HDFS)
async def hdfs():
    return await ops_hdfs.status()


@router.get('/kafka/offsets', response_model=Offsets)
async def offsets():
    return await ops_offsets.snapshot()


@router.get('/engagement', response_model=Engagement)
def engagement(session: Session = Depends(get_session)):
    return ops_engagement.summary(session)
