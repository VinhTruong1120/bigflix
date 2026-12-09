import React from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { HeroCarousel } from '../components/HeroCarousel';
import type { Movie } from '../lib/types';

vi.mock('../lib/api', () => ({ api: vi.fn() }));
vi.mock('next/link', () => ({ default: ({href, children}: {href: string; children: React.ReactNode}) => <a href={href}>{children}</a> }));

const mk = (id: number): Movie => ({id, title: `Phim ${id}`, year: 2000 + id, genres: ['Drama'], tmdb_id: id, poster_url: `/p${id}.jpg`, avg_rating: 4, n_ratings: 1});
const movies = [mk(1), mk(2), mk(3)];
const wrap = (ui: React.ReactElement) => render(<QueryClientProvider client={new QueryClient()}>{ui}</QueryClientProvider>);
const title = () => screen.getByRole('heading', {level: 1}).textContent;

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); });

test('auto_rotates_through_movies_and_wraps_around', () => {
  wrap(<HeroCarousel movies={movies} onSelect={() => {}} />);
  expect(title()).toBe('Phim 1');
  act(() => { vi.advanceTimersByTime(7000); });
  expect(title()).toBe('Phim 2');
  act(() => { vi.advanceTimersByTime(7000 * 2); });
  expect(title()).toBe('Phim 1');
});

test('keeps_rotating_while_hovered', () => {
  const {container} = wrap(<HeroCarousel movies={movies} onSelect={() => {}} />);
  fireEvent.mouseEnter(container.querySelector('.hero-live')!);
  act(() => { vi.advanceTimersByTime(7000); });
  expect(title()).toBe('Phim 2');
});

test('dots_jump_to_a_movie_and_mark_selection', () => {
  wrap(<HeroCarousel movies={movies} onSelect={() => {}} />);
  fireEvent.click(screen.getByRole('tab', {name: 'Phim 3: Phim 3'}));
  expect(title()).toBe('Phim 3');
  expect(screen.getByRole('tab', {name: 'Phim 3: Phim 3'})).toHaveAttribute('aria-selected', 'true');
  expect(screen.getByRole('tab', {name: 'Phim 1: Phim 1'})).toHaveAttribute('aria-selected', 'false');
});

test('single_movie_has_no_dots_or_rotation_and_empty_renders_nothing', () => {
  const {container, rerender} = wrap(<HeroCarousel movies={[mk(1)]} onSelect={() => {}} />);
  expect(screen.queryByRole('tablist')).toBeNull();
  act(() => { vi.advanceTimersByTime(30000); });
  expect(title()).toBe('Phim 1');
  rerender(<QueryClientProvider client={new QueryClient()}><HeroCarousel movies={[]} onSelect={() => {}} /></QueryClientProvider>);
  expect(container.querySelector('.hero')).toBeNull();
});

test('details_button_selects_the_current_movie', () => {
  const onSelect = vi.fn();
  wrap(<HeroCarousel movies={movies} onSelect={onSelect} />);
  fireEvent.click(screen.getByRole('button', {name: 'Chi tiết phim'}));
  expect(onSelect).toHaveBeenCalledWith(movies[0]);
});
