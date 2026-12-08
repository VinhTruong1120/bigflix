'use client';
import { displayTitle } from '../../../../lib/title';
import { use, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { api } from '../../../../lib/api';
import type { Movie } from '../../../../lib/types';
import { recordEvent } from '../../../../lib/events';
import { MovieCard } from '../../../../components/MovieCard';
import { useToast } from '../../../../components/ToastHost';
export default function Detail({params}:{params:Promise<{id:string}>}) {
  const {id}=use(params),show=useToast();const [busy,setBusy]=useState(false);
  const query=useQuery({queryKey:['movie',id],queryFn:()=>api<Movie>(`/api/movies/${encodeURIComponent(id)}`)});
  if(query.isPending)return <p>Đang tải phim…</p>;
  if(query.error)return <p role="alert">{query.error.message} <Link href="/">Về kho phim</Link></p>;
  const movie=query.data;
  return <section><Link href="/">← Khám phá</Link><div className="detail-grid"><MovieCard movie={movie} onSelect={()=>{}}/><div><span className="badge">{movie.genres.join(' · ')}</span><h1>{displayTitle(movie.title)}</h1><p>{movie.year??'—'} · ★ {movie.avg_rating.toFixed(2)} / 5</p><p className="muted">{movie.n_ratings.toLocaleString('vi-VN')} lượt đánh giá · MovieLens #{movie.id}</p><button className="primary" disabled={busy} onClick={async()=>{setBusy(true);try{await recordEvent(movie.id,'view');show('Đã ghi nhận lượt xem');}catch(e){show((e as Error).message);}finally{setBusy(false);}}}>▶ Xem</button></div></div></section>;
}
