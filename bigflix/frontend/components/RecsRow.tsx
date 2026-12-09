'use client';
import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { get, getToken } from '../lib/api';
import { openRecsStream } from '../lib/sse';
import { mergeRecs } from '../lib/recs';
import type { Movie, Recs } from '../lib/types';
import { MovieCard } from './MovieCard';
import { useToast } from './ToastHost';
export function RecsRow({onSelect}:{onSelect:(movie:Movie)=>void}) {
  const query=useQuery({queryKey:['recommendations'],queryFn:()=>get('/api/recommendations')});
  const [recs,setRecs]=useState<Recs>();
  const [items,setItems]=useState<(Movie & {isNew:boolean})[]>([]);
  const previous=useRef<Movie[]>([]);
  const show=useToast();
  useEffect(()=>{if(query.data){previous.current=query.data.items;setRecs(query.data);setItems(query.data.items.map(m=>({...m,isNew:false})));}},[query.data]);
  useEffect(()=>{
    const token=getToken();if(!token||!query.data) return;
    let highlight:ReturnType<typeof setTimeout>;
    let fingerprint=JSON.stringify(query.data);
    const stop=openRecsStream(token,next=>{
      const current=JSON.stringify(next);
      if(current===fingerprint)return;
      fingerprint=current;
      setItems(mergeRecs(previous.current,next).items);previous.current=next.items;setRecs(next);
      show(`Đề xuất đã cập nhật: +${next.top_genres[0]?.genre||'Phổ biến'}`);
      clearTimeout(highlight);highlight=setTimeout(()=>setItems(current=>current.map(m=>({...m,isNew:false}))),6000);
    });
    return ()=>{stop();clearTimeout(highlight);};
  },[query.data,show]);
  return <section id="recommended"><div className="section-head"><h2>Đề xuất cho bạn</h2><span className="badge">{recs?.source==='stream'?'Cập nhật từ Streaming':recs?.source==='personalized'?'Theo hành vi của bạn':'Phổ biến chung'}</span></div>
    <p className="muted">{recs?.top_genres.map(g=>`${g.genre} ${g.score.toFixed(2)}`).join(' · ')||'Xem phim để khám phá đề xuất theo sở thích.'}</p>
    {query.isPending&&<p>Đang tải đề xuất…</p>}{query.error&&<p role="alert">{query.error.message}</p>}
    <div className="movie-row">{items.map(m=><MovieCard key={m.id} movie={m} isNew={m.isNew} onSelect={onSelect}/>)}</div>
  </section>;
}
