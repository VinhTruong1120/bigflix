'use client';
import { displayTitle } from '../lib/title';
import React, { useState } from 'react';
import type { Movie } from '../lib/types';
export function MovieCard({movie,onSelect,isNew=false}:{movie:Movie;onSelect:(movie:Movie)=>void;isNew?:boolean}) {
  const [failed,setFailed]=useState(false);
  const genre=movie.genres[0]||'Drama';
  return <button className={`movie-card ${isNew?'new':''}`} onClick={()=>onSelect(movie)} aria-label={`Chi tiết ${displayTitle(movie.title)}`}>
    {movie.poster_url&&!failed ? <img className="poster" src={movie.poster_url} alt={displayTitle(movie.title)} loading="lazy" onError={()=>setFailed(true)}/> : <div className="poster gradient" data-testid="gradient-poster" data-genre={genre} style={{background:`var(--grad-${genre.toLowerCase().replace('sci-fi','scifi')}, var(--grad-drama))`}}><span className="genre">{genre}</span><strong className="monogram">{displayTitle(movie.title).split(' ').slice(0,2).map(w=>w[0]).join('')}</strong><span>★ {movie.avg_rating.toFixed(2)}</span></div>}
    <div className="movie-caption"><strong>{displayTitle(movie.title)}</strong><small>{movie.year??'—'} · ★ {movie.avg_rating.toFixed(2)}{isNew?' · Mới':''}{movie.is_free?' · Miễn phí':''}</small>{movie.is_free&&<span className="free-badge" aria-hidden="true">Miễn phí</span>}</div>
  </button>;
}
