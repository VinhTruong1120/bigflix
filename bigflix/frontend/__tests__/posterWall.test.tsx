import React from 'react';
import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import { PosterWall } from '../components/PosterWall';
import type { Movie } from '../lib/types';

const mk = (id: number, poster: string | null): Movie => ({id, title: `Phim ${id}`, year: 2000, genres: ['Drama'], tmdb_id: id, poster_url: poster, avg_rating: 4, n_ratings: 1});

test('wall_splits_posters_into_four_looping_columns_and_hides_from_assistive_tech', () => {
  const movies = Array.from({length: 8}, (_, i) => mk(i + 1, `/p${i + 1}.jpg`));
  const {container} = render(<PosterWall movies={movies} />);
  const wall = screen.getByTestId('poster-wall');
  expect(wall).toHaveAttribute('aria-hidden', 'true');
  const tracks = container.querySelectorAll('.poster-track');
  expect(tracks).toHaveLength(4);
  expect(tracks[1]).toHaveClass('reverse');
  expect(tracks[0]).not.toHaveClass('reverse');
  // each column holds its posters twice so the -50% translate loops seamlessly
  expect(container.querySelectorAll('img')).toHaveLength(16);
  expect(container.querySelector('img')).toHaveAttribute('alt', '');
});

test('strip_is_a_single_horizontal_track', () => {
  const {container} = render(<PosterWall movies={[mk(1, '/a.jpg'), mk(2, '/b.jpg'), mk(3, '/c.jpg')]} variant="strip" />);
  expect(screen.getByTestId('poster-strip')).toBeInTheDocument();
  expect(container.querySelectorAll('.poster-track')).toHaveLength(1);
  expect(container.querySelectorAll('img')).toHaveLength(6);
});

test('skips_movies_without_posters_and_renders_nothing_when_none', () => {
  const {container, rerender} = render(<PosterWall movies={[mk(1, null), mk(2, '/b.jpg')]} variant="strip" />);
  expect(container.querySelectorAll('img')).toHaveLength(2);
  rerender(<PosterWall movies={[mk(1, null)]} />);
  expect(container.firstChild).toBeNull();
});
