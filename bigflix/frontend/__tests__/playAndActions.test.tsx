import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, test, vi } from 'vitest';
import type { Movie } from '../lib/types';

vi.mock('../lib/api', () => ({ api: vi.fn() }));
vi.mock('next/link', () => ({ default: ({href, children}: {href: string; children: React.ReactNode}) => <a href={href}>{children}</a> }));
import { api } from '../lib/api';
import { PlayButton } from '../components/PlayButton';
import { MovieRating, WatchlistButton } from '../components/MovieActions';

const movie: Movie = {id: 7, title: 'Saw (2004)', year: 2004, genres: ['Horror'], tmdb_id: 1, poster_url: null, avg_rating: 3.3, n_ratings: 12};
const wrap = (ui: React.ReactElement) => render(<QueryClientProvider client={new QueryClient({defaultOptions: {queries: {retry: false}}})}>{ui}</QueryClientProvider>);
const sub = {plan: 'free', plan_name: 'Miễn phí', expires_at: null, plays_used: 1, plays_limit: 5};

test('play_shows_trailer_player_on_success', async () => {
  vi.mocked(api).mockResolvedValue({event_id: 1, trailer: {key: 'abc123', name: 'Official Trailer'}, subscription: sub});
  wrap(<PlayButton movie={movie} />);
  screen.getByRole('button', {name: '▶ Xem'}).click();
  const frame = await screen.findByTitle('Official Trailer');
  expect(frame).toHaveAttribute('src', expect.stringContaining('youtube-nocookie.com/embed/abc123'));
  expect(api).toHaveBeenCalledWith('/api/movies/7/play', {method: 'POST'});
  expect(screen.getByText(/đã dùng 1\/5 lượt/)).toBeInTheDocument();
  expect(screen.getByRole('dialog').parentElement).toBe(document.body);
});

test('play_shows_paywall_with_upgrade_link_on_402', async () => {
  vi.mocked(api).mockRejectedValue(Object.assign(new Error('Bạn đã dùng hết 5 lượt xem miễn phí'), {status: 402}));
  wrap(<PlayButton movie={movie} />);
  screen.getByRole('button', {name: '▶ Xem'}).click();
  expect(await screen.findByRole('alert')).toHaveTextContent('hết 5 lượt');
  expect(screen.getByRole('link', {name: /Nâng cấp gói/})).toHaveAttribute('href', '/billing');
  expect(screen.queryByRole('dialog')).toBeNull();
});

test('actions_rate_toggle_and_watchlist', async () => {
  const state = {rating: null, reaction: null, in_watchlist: false};
  vi.mocked(api).mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === 'PUT' && path.endsWith('/rating')) return {...state, rating: 4};
    if (init?.method === 'PUT' && path.includes('/watchlist/')) return {...state, in_watchlist: true};
    return state;
  });
  wrap(<><MovieRating movieId={7} /><WatchlistButton movieId={7} /></>);
  const star = await screen.findByRole('button', {name: '4 sao'});
  await waitFor(() => expect(star).toBeEnabled());
  star.click();
  await waitFor(() => expect(screen.getByRole('button', {name: '4 sao'})).toHaveAttribute('aria-pressed', 'true'));
  expect(api).toHaveBeenCalledWith('/api/movies/7/rating', {method: 'PUT', body: JSON.stringify({stars: 4})});
  screen.getByRole('button', {name: '+ Xem sau'}).click();
  expect(await screen.findByRole('button', {name: /Đã trong danh sách/})).toBeInTheDocument();
});

test('play_free_film_shows_full_movie_embed_with_license', async () => {
  vi.mocked(api).mockResolvedValue({event_id: 2, trailer: null, subscription: sub,
    stream: {embed_url: 'https://archive.org/embed/Sintel', source_url: 'https://archive.org/details/Sintel', license: 'CC BY 3.0', credit: '(c) Blender Foundation'}});
  wrap(<PlayButton movie={{...movie, is_free: true}} />);
  screen.getByRole('button', {name: '▶ Xem'}).click();
  const frame = await screen.findByTitle('Phim Saw');
  expect(frame).toHaveAttribute('src', 'https://archive.org/embed/Sintel');
  expect(screen.getByText('CC BY 3.0')).toBeInTheDocument();
  expect(screen.getByRole('link', {name: /Internet Archive/})).toHaveAttribute('href', 'https://archive.org/details/Sintel');
});
