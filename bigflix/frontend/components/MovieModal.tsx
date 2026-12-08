'use client';
import { displayTitle } from '../lib/title';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import type { Movie } from '../lib/types';
import { recordEvent } from '../lib/events';
import { MovieCard } from './MovieCard';
import { useToast } from './ToastHost';
export function MovieModal({movie,onClose}:{movie:Movie;onClose:()=>void}) {
  const ref=useRef<HTMLDialogElement>(null),show=useToast();const [busy,setBusy]=useState(false);
  useEffect(()=>{const element=ref.current;const active=document.activeElement as HTMLElement;element?.showModal();return ()=>{element?.close();active?.focus();};},[]);
  async function watch(){setBusy(true);try{await recordEvent(movie.id,'view');show(`Đã ghi nhận lượt xem: ${displayTitle(movie.title)}`);}catch(e){show((e as Error).message);}finally{setBusy(false);}}
  return <dialog ref={ref} onCancel={onClose} onClick={e=>{if(e.target===e.currentTarget)onClose();}} aria-labelledby="modal-title"><button className="close" autoFocus onClick={onClose} aria-label="Đóng">✕</button><div className="detail-grid"><MovieCard movie={movie} onSelect={()=>{}}/><div><span className="badge">{movie.genres.join(' · ')}</span><h2 id="modal-title">{displayTitle(movie.title)}</h2><p>{movie.year??'—'} · ★ {movie.avg_rating.toFixed(2)} / 5</p><p className="muted">{movie.n_ratings.toLocaleString('vi-VN')} lượt đánh giá</p><p>Khám phá thêm những bộ phim hợp với sở thích của bạn qua mỗi lượt xem.</p><div className="actions"><button className="primary" disabled={busy} onClick={watch}>▶ Xem</button><Link className="button" href={`/movies/${movie.id}`} onClick={()=>void recordEvent(movie.id,'detail').catch(e=>show(e.message))}>Chi tiết</Link></div></div></div></dialog>;
}
