import React from 'react';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, test, vi } from 'vitest';
import { EngagementPanel } from '../components/EngagementPanel';

vi.mock('../lib/api', () => ({ get: vi.fn() }));
vi.mock('../charts/PipelineCharts', () => ({ PipelineChart: ({data}: {data: unknown[]}) => <div data-testid="chart">{data.length} điểm</div> }));
import { get } from '../lib/api';

const wrap = () => render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><EngagementPanel/></QueryClientProvider>);
const data = {
  totals:{users:12,views:340,ratings:25,avg_stars:4.2,likes:9,dislikes:3,comments:7,watchlist:5,payments:2,revenue_vnd:238000},
  views_per_day:[{day:'2026-12-08',count:4},{day:'2026-12-09',count:6}],
  top_movies:[{id:1,title:'Matrix, The (1999)',views:8}], top_genres:[{genre:'Action',views:14}], plans:[{plan:'standard',users:2}],
};

test('shows_totals_charts_top_movies_and_plans', async () => {
  vi.mocked(get).mockResolvedValue(data as never);
  wrap();
  expect(await screen.findByText('Lượt xem')).toBeTruthy();
  expect(screen.getByText('4.20★', {exact: false})).toBeTruthy();
  expect(screen.getByText('9 / 3')).toBeTruthy();
  expect(screen.getByText('238.000 ₫')).toBeTruthy();
  expect(screen.getAllByTestId('chart')).toHaveLength(2);
  expect(screen.getByText('The Matrix')).toBeTruthy();
  expect(screen.getByText('2 người')).toBeTruthy();
  expect(get).toHaveBeenCalledWith('/api/ops/engagement');
});

test('shows_error_when_endpoint_fails', async () => {
  vi.mocked(get).mockRejectedValue(new Error('x'));
  wrap();
  expect(await screen.findByRole('alert')).toBeTruthy();
});
