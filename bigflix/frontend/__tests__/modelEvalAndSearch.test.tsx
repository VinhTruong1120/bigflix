import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, test, vi } from 'vitest';

const push = vi.fn();
vi.mock('next/navigation', () => ({ useRouter: () => ({ push }) }));
vi.mock('next/link', () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode; [k: string]: unknown }) => <a href={href} {...rest}>{children}</a> }));
vi.mock('../lib/api', () => ({ api: vi.fn() }));
vi.mock('../charts/PipelineCharts', () => ({ PipelineChart: ({ data }: { data: unknown[] }) => <div data-testid="eval-chart">{data.length}</div> }));

import { api } from '../lib/api';
import { ModelEvalPanel } from '../components/ModelEvalPanel';
import { HeaderSearch } from '../components/HeaderSearch';

const wrap = (ui: React.ReactElement) =>
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{ui}</QueryClientProvider>);

test('model_eval_panel_renders_rmse_mae_comparison_table', () => {
  render(
    <ModelEvalPanel
      isError={false}
      als={{
        rmse: 0.8151,
        mae: 0.6312,
        rank: 12,
        max_iter: 8,
        reg: 0.1,
        n_users: 133891,
        n_movies: 10326,
        n_train: 21383431,
        n_test: 2379315,
        train_seconds: 78.5,
        benchmarks: [
          { id: 'global_mean', name: 'Global Mean (μ)', rmse: 1.0607, mae: 0.8412, is_primary: false },
          { id: 'als', name: 'Spark ALS (rank=12, reg=0.1)', rmse: 0.8151, mae: 0.6312, is_primary: true },
        ],
      }}
    />,
  );
  expect(screen.getByText('Đánh giá mô hình gợi ý · RMSE & MAE')).toBeInTheDocument();
  expect(screen.getByText('Global Mean (μ)')).toBeInTheDocument();
  expect(screen.getByText('Spark ALS (rank=12, reg=0.1)')).toBeInTheDocument();
  expect(screen.getByText('0.8151')).toBeInTheDocument();
  expect(screen.getByText('0.6312')).toBeInTheDocument();
  expect(screen.getByText('Đang vận hành')).toBeInTheDocument();
  expect(screen.getByTestId('eval-chart')).toHaveTextContent('2');
});

test('header_search_shows_live_results_and_submits_query', async () => {
  vi.mocked(api).mockResolvedValue({
    items: [{ id: 2571, title: 'Matrix, The (1999)', year: 1999, genres: ['Action', 'Sci-Fi'], tmdb_id: 603, poster_url: null, avg_rating: 4.15, n_ratings: 72674 }],
    total: 3,
  });
  wrap(<HeaderSearch />);
  const input = screen.getByLabelText('Tìm kiếm phim theo tên');
  fireEvent.change(input, { target: { value: 'The Matrix' } });
  expect(await screen.findByText('The Matrix')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: /Xem tất cả 3 kết quả/ })).toHaveAttribute('href', '/?q=The%20Matrix');
  fireEvent.submit(input.closest('form')!);
  expect(push).toHaveBeenCalledWith('/?q=The%20Matrix');
});
