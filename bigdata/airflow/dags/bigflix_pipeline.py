"""Airflow DAG: kiểm tra và chạy pipeline Big Data (HDFS, Kafka, Spark, ALS) qua SSH."""
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

BOOT = '192.168.100.31:9092'
KAFKA = f"ssh zk-node1 'docker exec kafka {{cmd}}'"
PROJECT = '/Users/vinh/Desktop/ETECHS/TH_BigData/Group23/bigdata'

with DAG('bigflix_pipeline', start_date=datetime(2026, 10, 1), schedule=None, catchup=False,
         tags=['bigdata']) as dag:
    check_hdfs = BashOperator(
        task_id='check_hdfs',
        bash_command="ssh hadoop-master 'hdfs dfs -ls /movielens && hdfs dfsadmin -report | head -n 12'")
    check_kafka = BashOperator(
        task_id='check_kafka_topics',
        bash_command=KAFKA.format(cmd=f'kafka-topics --bootstrap-server {BOOT} --describe'))
    show_als = BashOperator(
        task_id='show_als_metrics',
        bash_command="ssh hadoop-master 'hdfs dfs -cat /movielens/model/metrics.json'")
    check_stream = BashOperator(
        task_id='check_streaming_job',
        bash_command="ssh hadoop-master 'jps | grep SparkSubmit'")
    produce = BashOperator(
        task_id='produce_horror_events',
        bash_command=f'{PROJECT}/.venv/bin/python {PROJECT}/streaming/event_producer.py --scenario horror')
    consume = BashOperator(
        task_id='read_recommendations',
        bash_command=KAFKA.format(
            cmd=f'kafka-console-consumer --bootstrap-server {BOOT} --topic recommendations '
                '--from-beginning --max-messages 3 --timeout-ms 20000'))

    [check_hdfs, check_kafka] >> show_als >> check_stream >> produce >> consume
