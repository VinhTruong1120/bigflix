'use client';
import React from 'react';
import { PipelineChart } from '../charts/PipelineCharts';
import { formatInt } from '../lib/format';
import type { Metrics, ModelBenchmark } from '../lib/types';

const fmt4 = (n: number | null | undefined) => (typeof n === 'number' && Number.isFinite(n) ? n.toFixed(4) : '—');
const shortLabel = (b: ModelBenchmark) => {
  if (b.id === 'global_mean') return 'Global Mean';
  if (b.id === 'movie_mean') return 'Movie Mean';
  if (b.id === 'user_item_bias') return 'User+Movie Bias';
  if (b.id === 'als') return 'Spark ALS';
  return b.name;
};

/** Offline model evaluation table & grouped RMSE/MAE comparison chart. */
export function ModelEvalPanel({ als, isError }: { als?: Metrics['als']; isError: boolean }) {
  if (isError) {
    return (
      <section className="panel wide">
        <h2>Đánh giá mô hình gợi ý · RMSE &amp; MAE</h2>
        <p role="alert">không kết nối được</p>
      </section>
    );
  }
  if (!als) {
    return (
      <section className="panel wide">
        <h2>Đánh giá mô hình gợi ý · RMSE &amp; MAE</h2>
        <p>Đang tải…</p>
      </section>
    );
  }

  const rows: ModelBenchmark[] = als.benchmarks?.length
    ? als.benchmarks
    : [{
        id: 'als',
        name: `Spark ALS (rank=${als.rank}${als.reg != null ? `, reg=${als.reg}` : ''})`,
        rmse: als.rmse,
        mae: als.mae ?? Number.NaN,
        is_primary: true,
      }];

  const baselineRmse = rows.find(r => r.id === 'global_mean')?.rmse ?? rows[0]?.rmse;
  const chartData = rows
    .filter(r => Number.isFinite(r.rmse) && Number.isFinite(r.mae))
    .map(r => ({ label: shortLabel(r), rmse: Number(r.rmse.toFixed(4)), mae: Number(r.mae.toFixed(4)) }));

  return (
    <>
      <section className="panel">
        <h2>Đánh giá mô hình gợi ý · RMSE &amp; MAE</h2>
        <p className="muted eval-meta">
          MovieLens 25M · Train {formatInt(als.n_train)}
          {als.n_test ? ` / Test ${formatInt(als.n_test)}` : ''} · {formatInt(als.n_users)} user × {formatInt(als.n_movies)} phim · rank {als.rank} · {als.train_seconds.toFixed(1)} s
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mô hình</th>
                <th>RMSE ↓</th>
                <th>MAE ↓</th>
                <th>Cải thiện RMSE</th>
                <th>Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => {
                const gain = baselineRmse && baselineRmse > 0 && row.id !== 'global_mean'
                  ? ((baselineRmse - row.rmse) / baselineRmse) * 100
                  : null;
                return (
                  <tr key={row.id} className={row.is_primary ? 'eval-row-primary' : undefined}>
                    <td><strong>{row.name}</strong></td>
                    <td>{fmt4(row.rmse)}</td>
                    <td>{fmt4(row.mae)}</td>
                    <td>{gain === null ? 'Đường cơ sở' : `−${gain.toFixed(1)}%`}</td>
                    <td>{row.is_primary ? <span className="badge">Đang vận hành</span> : <span className="muted">Đối chứng</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel">
        <h2>So sánh sai số RMSE &amp; MAE</h2>
        <PipelineChart
          data={chartData}
          sharedAxis
          yLabel="sai số (sao)"
          series={[
            { key: 'rmse', label: 'RMSE', bar: true, format: v => fmt4(v) },
            { key: 'mae', label: 'MAE', bar: true, format: v => fmt4(v) },
          ]}
        />
      </section>
    </>
  );
}
