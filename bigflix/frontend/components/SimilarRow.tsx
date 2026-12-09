'use client';
import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import type { Movie } from '../lib/types';
import { MovieCard } from './MovieCard';
export function SimilarRow({movieId,onSelect}:{movieId:number;onSelect:(movie:Movie)=>void}) {
  const query=useQuery({queryKey:['similar',movieId],queryFn:()=>api<Movie[]>(`/api/movies/${movieId}/similar`)});
  if(query.isPending)return <p className="muted" role="status">Đang tải phim liên quan…</p>;
  if(query.error)return <p role="alert">{query.error.message}</p>;
  if(!query.data.length)return null;
  return <section className="similar" aria-label="Phim liên quan"><h3>Phim liên quan</h3><div className="movie-row">{query.data.map(m=><MovieCard key={m.id} movie={m} onSelect={onSelect}/>)}</div></section>;
}
