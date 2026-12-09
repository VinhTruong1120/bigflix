'use client';
import React, { useEffect, useState } from 'react';
import { displayTitle } from '../lib/title';
import type { Movie } from '../lib/types';
import { MovieCard } from './MovieCard';
import { PlayButton } from './PlayButton';
const INTERVAL=7000;
/** Featured-movie hero: crossfading blurred backdrop, staggered text, floating poster that tilts with the mouse. */
export function HeroCarousel({movies,onSelect}:{movies:Movie[];onSelect:(movie:Movie)=>void}) {
  const [index,setIndex]=useState(0),[playing,setPlaying]=useState(false),[reduced,setReduced]=useState(false);
  const [tilt,setTilt]=useState({x:0,y:0});
  useEffect(()=>{const q=window.matchMedia?.('(prefers-reduced-motion: reduce)');if(!q)return;setReduced(q.matches);const on=(e:MediaQueryListEvent)=>setReduced(e.matches);q.addEventListener?.('change',on);return ()=>q.removeEventListener?.('change',on);},[]);
  const paused=playing||reduced||movies.length<2;
  useEffect(()=>{if(paused)return;const t=setInterval(()=>setIndex(i=>(i+1)%movies.length),INTERVAL);return ()=>clearInterval(t);},[paused,movies.length,index]);
  const movie=movies[index];
  if(!movie) return null;
  function move(e:React.MouseEvent<HTMLDivElement>) {
    const r=e.currentTarget.getBoundingClientRect();
    setTilt({x:((e.clientY-r.top)/r.height-.5)*-14,y:((e.clientX-r.left)/r.width-.5)*14});
  }
  return <section className="hero hero-live" aria-roledescription="carousel" aria-label="Phim nổi bật">
    {movies.map((m,i)=>m.poster_url&&<div key={m.id} className={`hero-bg ${i===index?'active':''}`} style={{backgroundImage:`url(${m.poster_url})`}} aria-hidden="true"/>)}
    <div className="hero-copy" key={movie.id}>
      <span className="eyebrow">MOVIELENS · KHÁM PHÁ ĐIỆN ẢNH</span>
      <h1>{displayTitle(movie.title)}</h1>
      <p className="meta">{movie.genres.join(' · ')} · {movie.year} · ★ {movie.avg_rating.toFixed(2)}</p>
      <p className="hero-description">Mỗi bộ phim mở ra một thế giới.<br/>Mỗi lượt xem mang đến những đề xuất hợp với bạn hơn.</p>
      <div className="actions"><PlayButton movie={movie} label="▶ Xem ngay" onOpenChange={setPlaying}/><button onClick={()=>onSelect(movie)}>Chi tiết phim</button></div>
    </div>
    <div className="hero-poster" key={`poster-${movie.id}`} onMouseMove={move} onMouseLeave={()=>setTilt({x:0,y:0})} style={{'--tx':`${tilt.x}deg`,'--ty':`${tilt.y}deg`} as React.CSSProperties}><MovieCard movie={movie} onSelect={onSelect}/></div>
    {movies.length>1&&<div className="hero-dots" role="tablist" aria-label="Chọn phim nổi bật">{movies.map((m,i)=><button key={m.id} role="tab" aria-selected={i===index} aria-label={`Phim ${i+1}: ${displayTitle(m.title)}`} className={i===index?'on':''} onClick={()=>setIndex(i)}/>)}</div>}
    {!paused&&<span className="hero-progress" key={index} style={{animationDuration:`${INTERVAL}ms`}} aria-hidden="true"/>}
  </section>;
}
