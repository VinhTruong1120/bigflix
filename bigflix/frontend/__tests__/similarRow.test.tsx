import React from 'react';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, test, vi } from 'vitest';
import { SimilarRow } from '../components/SimilarRow';
import type { Movie } from '../lib/types';

const movie: Movie = {id:8957,title:'Saw',year:2004,genres:['Horror'],tmdb_id:null,poster_url:null,avg_rating:3.3,n_ratings:12};

vi.mock('../lib/api', () => ({ api: vi.fn() }));
import { api } from '../lib/api';

const wrap = (ui: React.ReactElement) => render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}>{ui}</QueryClientProvider>);

test('renders_related_movies_and_selects_on_click', async () => {
  vi.mocked(api).mockResolvedValue([movie]);
  const onSelect = vi.fn();
  wrap(<SimilarRow movieId={1} onSelect={onSelect} />);
  const card = await screen.findByRole('button', {name: 'Chi tiết Saw'});
  card.click();
  expect(onSelect).toHaveBeenCalledWith(movie);
  expect(api).toHaveBeenCalledWith('/api/movies/1/similar');
});

test('renders_nothing_when_no_related_movies', async () => {
  vi.mocked(api).mockResolvedValue([]);
  wrap(<SimilarRow movieId={2} onSelect={() => {}} />);
  await screen.findByRole('status').catch(() => null);
  await vi.waitFor(() => expect(screen.queryByRole('status')).toBeNull());
  expect(screen.queryByText('Phim liên quan')).toBeNull();
});
