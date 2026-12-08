import React from 'react';
import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import { MovieCard } from '../components/MovieCard';
import type { Movie } from '../lib/types';
export const movie: Movie = {id:8957,title:'Saw',year:2004,genres:['Horror'],tmdb_id:null,poster_url:null,avg_rating:3.3,n_ratings:12};
test('renders_gradient_when_poster_url_null', () => {
  render(<MovieCard movie={movie} onSelect={() => {}} />);
  expect(screen.getByTestId('gradient-poster')).toHaveAttribute('data-genre','Horror');
  expect(screen.queryByRole('img')).toBeNull();
});

test('renders_clean_title_in_caption_and_accessible_labels', () => {
  const rawMovie = {...movie, title: 'Shawshank Redemption, The (1994)', poster_url: '/poster.jpg'};
  render(<MovieCard movie={rawMovie} onSelect={() => {}} />);
  expect(screen.getByRole('button', {name: 'Chi tiết The Shawshank Redemption'})).toBeInTheDocument();
  expect(screen.getByRole('img')).toHaveAttribute('alt', 'The Shawshank Redemption');
  expect(screen.getByText('The Shawshank Redemption')).toBeInTheDocument();
  expect(rawMovie.title).toBe('Shawshank Redemption, The (1994)');
});
