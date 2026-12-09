'use client';
import { displayTitle } from '../../../../lib/title';
import { use } from 'react';
import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { PlayButton } from '../../../../components/PlayButton';
import { WatchlistButton } from '../../../../components/MovieActions';
import { Comments } from '../../../../components/Comments';
import { SimilarRow } from '../../../../components/SimilarRow';
import { api } from '../../../../lib/api';
import type { Movie } from '../../../../lib/types';
import { recordEvent } from '../../../../lib/events';
import { MovieCard } from '../../../../components/MovieCard';
import { useToast } from '../../../../components/ToastHost';
export default function Detail({params}:{params:Promise<{id:string}>}) {
  const {id}=use(params),show=useToast(),router=useRouter();
  const query=useQuery({queryKey:['movie',id],queryFn:()=>api<Movie>(`/api/movies/${encodeURIComponent(id)}`)});
  if(query.isPending)return <p>Đang tải phim…</p>;
  if(query.error)return <p role="alert">{query.error.message} <Link href="/">Về kho phim</Link></p>;
  const movie=query.data;
  return <section><Link href="/">← Khám phá</Link><div className="detail-grid"><MovieCard movie={movie} onSelect={()=>{}}/><div><span className="badge">{movie.genres.join(' · ')}</span><h1>{displayTitle(movie.title)}</h1><p>{movie.year??'—'} · ★ {movie.avg_rating.toFixed(2)} / 5</p><p className="muted">{movie.n_ratings.toLocaleString('vi-VN')} lượt đánh giá · MovieLens #{movie.id}</p>{movie.overview?<p className="overview">{movie.overview}</p>:<p className="muted">Chưa có mô tả cho phim này.</p>}<div className="actions"><PlayButton movie={movie}/><WatchlistButton movieId={movie.id}/></div></div></div><Comments movieId={movie.id}/><SimilarRow movieId={movie.id} onSelect={m=>{void recordEvent(m.id,'detail').catch(e=>show(e.message));router.push(`/movies/${m.id}`);}}/></section>;
}
