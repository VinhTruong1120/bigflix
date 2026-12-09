import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, test, vi } from 'vitest';

vi.mock('../lib/api', () => ({ api: vi.fn(), get: vi.fn() }));
import { api, get } from '../lib/api';
import { Comments } from '../components/Comments';

const wrap = (ui: React.ReactElement) => render(<QueryClientProvider client={new QueryClient({defaultOptions: {queries: {retry: false}}})}>{ui}</QueryClientProvider>);
const mk = (id: number, mine: boolean, body = `nội dung ${id}`, extra = {}) => ({id, user_id: id, username: `u${id}`, body, created_at: '2026-12-09T09:00:00Z', mine, rating: null, reaction: null, ...extra});

test('lists_comments_and_only_shows_delete_for_own_comments', async () => {
  vi.mocked(get).mockResolvedValue({id: 1, username: 'alice', is_admin: false});
  vi.mocked(api).mockResolvedValue({items: [mk(2, false), mk(1, true)], total: 2});
  wrap(<Comments movieId={5} />);
  expect(await screen.findByText('nội dung 2')).toBeInTheDocument();
  expect(screen.getByText('Bình luận (2)')).toBeInTheDocument();
  expect(screen.getByRole('button', {name: 'Xóa bình luận của u1'})).toBeInTheDocument();
  expect(screen.queryByRole('button', {name: 'Xóa bình luận của u2'})).toBeNull();
});

test('admin_can_delete_any_comment', async () => {
  vi.mocked(get).mockResolvedValue({id: 9, username: 'admin', is_admin: true});
  vi.mocked(api).mockResolvedValue({items: [mk(2, false)], total: 1});
  wrap(<Comments movieId={5} />);
  expect(await screen.findByRole('button', {name: 'Xóa bình luận của u2'})).toBeInTheDocument();
});

test('posts_trimmed_comment_via_api_and_html_is_rendered_as_text', async () => {
  vi.mocked(get).mockResolvedValue({id: 1, username: 'alice', is_admin: false});
  vi.mocked(api).mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === 'POST') return mk(3, true);
    return {items: [mk(7, false, '<b>in đậm?</b>')], total: 1};
  });
  wrap(<Comments movieId={5} />);
  expect(await screen.findByText('<b>in đậm?</b>')).toBeInTheDocument(); // literal text, not markup
  const submit = screen.getByRole('button', {name: 'Đăng bình luận'});
  expect(submit).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Viết bình luận'), {target: {value: 'Phim rất hay'}});
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  await waitFor(() => expect(api).toHaveBeenCalledWith('/api/movies/5/comments', {method: 'POST', body: JSON.stringify({body: 'Phim rất hay'})}));
});

test('shows_empty_state', async () => {
  vi.mocked(get).mockResolvedValue({id: 1, username: 'alice', is_admin: false});
  vi.mocked(api).mockResolvedValue({items: [], total: 0});
  wrap(<Comments movieId={5} />);
  expect(await screen.findByText(/Hãy là người đầu tiên/)).toBeInTheDocument();
});


test('rating_controls_sit_with_the_form_and_comments_show_author_stars_and_like', async () => {
  vi.mocked(get).mockResolvedValue({id: 1, username: 'alice', is_admin: false});
  vi.mocked(api).mockImplementation(async (path: string) => {
    if (path.endsWith('/me')) return {rating: null, reaction: null, in_watchlist: false};
    return {items: [mk(2, false, 'hay', {rating: 4, reaction: 'like'}), mk(3, false, 'chán', {rating: 1, reaction: 'dislike'}), mk(4, false, 'ok')], total: 3};
  });
  wrap(<Comments movieId={5} />);
  expect(await screen.findByRole('group', {name: 'Chấm sao'})).toBeInTheDocument();
  expect(screen.getByRole('button', {name: '👍 Thích'})).toBeInTheDocument();
  expect(await screen.findByRole('img', {name: '4 sao'})).toBeInTheDocument();
  expect(screen.getByRole('img', {name: '1 sao'})).toBeInTheDocument();
  expect(screen.getByRole('img', {name: 'Thích'})).toBeInTheDocument();
  expect(screen.getByRole('img', {name: 'Không thích'})).toBeInTheDocument();
  expect(screen.getAllByRole('img')).toHaveLength(4); // comment 'ok' has no rating or reaction badge
});
