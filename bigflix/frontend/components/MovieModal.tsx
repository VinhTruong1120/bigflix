'use client';
import { displayTitle } from '../lib/title';
import Link from 'next/link';
import { useEffect, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import type { Movie } from '../lib/types';
import { recordEvent } from '../lib/events';
import { MovieCard } from './MovieCard';
import { WatchlistButton } from './MovieActions';
import { PlayButton } from './PlayButton';
import { SimilarRow } from './SimilarRow';
import { Comments } from './Comments';
import { useToast } from './ToastHost';
export function MovieModal({movie,onClose,onSelect}:{movie:Movie;onClose:()=>void;onSelect?:(movie:Movie)=>void}) {
  const ref=useRef<HTMLDialogElement>(null),show=useToast();
  const full=useQuery({queryKey:['movie',String(movie.id)],queryFn:()=>api<Movie>(`/api/movies/${movie.id}`)});
  useEffect(()=>{ref.current?.scrollTo({top:0});},[movie.id]);
  useEffect(()=>{const element=ref.current;const active=document.activeElement as HTMLElement;element?.showModal();return ()=>{element?.close();active?.focus();};},[]);
  return <dialog ref={ref} onCancel={onClose} onClick={e=>{if(e.target===e.currentTarget)onClose();}} aria-labelledby="modal-title"><button className="close" autoFocus onClick={onClose} aria-label="Đóng">✕</button><div className="detail-grid"><MovieCard movie={movie} onSelect={()=>{}}/><div><span className="badge">{movie.genres.join(' · ')}</span><h2 id="modal-title">{displayTitle(movie.title)}</h2><p>{movie.year??'—'} · ★ {movie.avg_rating.toFixed(2)} / 5</p><p className="muted">{movie.n_ratings.toLocaleString('vi-VN')} lượt đánh giá</p>{full.isPending?<p className="muted" role="status">Đang tải nội dung phim…</p>:full.data?.overview?<p className="overview">{full.data.overview}</p>:<p className="muted">Chưa có mô tả cho phim này.</p>}<div className="actions"><PlayButton movie={movie}/><WatchlistButton movieId={movie.id}/><Link className="button" href={`/movies/${movie.id}`} onClick={()=>void recordEvent(movie.id,'detail').catch(e=>show(e.message))}>Chi tiết</Link></div></div></div><Comments movieId={movie.id}/>{onSelect&&<SimilarRow movieId={movie.id} onSelect={onSelect}/>}</dialog>;
}
