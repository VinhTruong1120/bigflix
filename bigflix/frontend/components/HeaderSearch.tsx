'use client';
import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { displayTitle } from '../lib/title';
import type { Catalog } from '../lib/types';

/** Global header movie-title search with live autocomplete dropdown and full-page search submit. */
export function HeaderSearch() {
  const router = useRouter();
  const [text, setText] = useState('');
  const [debounced, setDebounced] = useState('');
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(text.trim()), 220);
    return () => clearTimeout(t);
  }, [text]);

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpen(false);
    }
    document.addEventListener('mousedown', onDocClick);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDocClick);
      window.removeEventListener('keydown', onKey);
    };
  }, []);

  const query = useQuery({
    queryKey: ['header-search', debounced],
    queryFn: () => api<Catalog>(`/api/movies?${new URLSearchParams({ q: debounced, limit: '6', sort: 'popular' })}`),
    enabled: debounced.length >= 2,
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = text.trim();
    setOpen(false);
    router.push(q ? `/?q=${encodeURIComponent(q)}` : '/');
  }

  return (
    <div className="header-search" ref={boxRef}>
      <form role="search" onSubmit={submit}>
        <input
          type="search"
          aria-label="Tìm kiếm phim theo tên"
          placeholder="Tìm tên phim…"
          value={text}
          onFocus={() => setOpen(true)}
          onChange={e => { setText(e.target.value); setOpen(true); }}
        />
        {text && (
          <button
            type="button"
            className="search-clear"
            aria-label="Xóa từ khóa tìm kiếm"
            onClick={() => { setText(''); setDebounced(''); setOpen(false); }}
          >
            ✕
          </button>
        )}
      </form>
      {open && debounced.length >= 2 && (
        <div className="search-dropdown" role="listbox" aria-label="Gợi ý phim theo tên">
          {query.isPending && <p className="search-empty">Đang tìm phim…</p>}
          {query.isError && <p className="search-empty" role="alert">Không tải được kết quả</p>}
          {query.data && query.data.items.length === 0 && (
            <p className="search-empty">Không tìm thấy phim nào cho “{debounced}”.</p>
          )}
          {query.data?.items.map(m => (
            <Link
              key={m.id}
              href={`/movies/${m.id}`}
              className="search-option"
              role="option"
              aria-selected={false}
              onClick={() => setOpen(false)}
            >
              {m.poster_url
                ? <img src={m.poster_url} alt="" className="search-thumb" />
                : <span className="search-thumb search-thumb-fallback">{displayTitle(m.title)[0] ?? 'F'}</span>}
              <span className="search-info">
                <strong>{displayTitle(m.title)}</strong>
                <small>{m.year ?? '—'} · {m.genres.slice(0, 2).join(', ') || 'Phim'} · ★ {m.avg_rating.toFixed(1)}</small>
              </span>
            </Link>
          ))}
          {query.data && query.data.total > 0 && (
            <Link
              href={`/?q=${encodeURIComponent(debounced)}`}
              className="search-footer"
              onClick={() => setOpen(false)}
            >
              Xem tất cả {query.data.total.toLocaleString('vi-VN')} kết quả cho “{debounced}” →
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
