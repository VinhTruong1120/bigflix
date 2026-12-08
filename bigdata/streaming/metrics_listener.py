"""Publish finished micro-batch measurements without failing the main query."""
import json
import logging
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from threading import Event

from pyspark.sql.streaming.listener import StreamingQueryListener

LOG = logging.getLogger(__name__)


class MetricsListener(StreamingQueryListener):
    def __init__(self, spark, mode, bootstrap, topic='stream-metrics', directory=None):
        super().__init__()
        self.terminated = Event()
        self._session = spark
        self.mode = mode
        self.bootstrap = bootstrap
        self.topic = topic
        self.directory = Path(directory) if directory else None

    def onQueryStarted(self, event):
        pass

    def onQueryIdle(self, event):
        pass

    def onQueryTerminated(self, event):
        self.terminated.set()

    def onQueryProgress(self, event):
        try:
            progress = event.progress
            metric = dict(
                ts=int(datetime.fromisoformat(progress.timestamp.replace('Z', '+00:00')).timestamp() * 1000),
                batch_id=int(progress.batchId),
                num_input_rows=int(progress.numInputRows),
                input_rows_per_sec=float(progress.inputRowsPerSecond),
                processed_rows_per_sec=float(progress.processedRowsPerSecond),
                batch_duration_ms=int(progress.durationMs.get('triggerExecution', 0)),
                state_rows=sum(int(operator.numRowsTotal) for operator in progress.stateOperators),
            )
            value = json.dumps(metric, allow_nan=False)
            if self.mode == 'kafka':
                (self._session.createDataFrame([('progress', value)], 'key string, value string')
                 .selectExpr('CAST(key AS STRING) key', 'CAST(value AS STRING) value')
                 .write.format('kafka')
                 .option('kafka.bootstrap.servers', self.bootstrap)
                 .option('topic', self.topic).save())
            elif self.mode == 'file':
                self.directory.mkdir(parents=True, exist_ok=True)
                (self.directory / f'batch-{metric["batch_id"]}-{uuid4().hex}.json').write_text(
                    value + '\n', encoding='utf-8')
        except Exception:
            LOG.warning('Unable to publish streaming batch metric', exc_info=True)
