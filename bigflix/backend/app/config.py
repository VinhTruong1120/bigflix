from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra='ignore')
    database_url: str = 'postgresql+psycopg://bigflix:bigflix@127.0.0.1:54329/bigflix'
    jwt_secret: str = Field(default='', repr=False)
    jwt_expire_minutes: int = 720
    kafka_bootstrap: str = '192.168.100.31:9092,192.168.100.32:9092,192.168.100.33:9092'
    tmdb_api_key: str = Field(default='', repr=False)
    tmdb_base_url: str = 'https://api.tmdb.org/3'
    zk_hosts: str = '192.168.100.31:2181,192.168.100.32:2181,192.168.100.33:2181'
    spark_master_url: str = 'http://192.168.100.168:8080'
    spark_driver_url: str = 'http://192.168.100.168:4040'
    spark_workers: str = '192.168.100.193,192.168.100.172'
    hdfs_namenode_url: str = 'http://192.168.100.168:9870'
    hdfs_datanodes: str = '192.168.100.193,192.168.100.172'
    admin_username: str = ''
    admin_password: str = Field(default='', repr=False)
    kafka_enabled: bool = True
    cors_origins: str = 'http://localhost:3000,http://127.0.0.1:3000'
    data_dir: Path = Path('../../bigdata/data/processed')


@lru_cache
def get_settings() -> Settings:
    return Settings()
