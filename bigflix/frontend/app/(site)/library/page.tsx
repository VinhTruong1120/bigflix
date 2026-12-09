'use client';
import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../lib/api';
import { displayTitle } from '../../../lib/title';
import { recordEvent } from '../../../lib/events';
import type { HistoryItem, Movie } from '../../../lib/types';
import { MovieCard } from '../../../components/MovieCard';
import { MovieModal } from '../../../components/MovieModal';
import { useToast } from '../../../components/ToastHost';
export default function Library() {
  const [tab,setTab]=useState<'watchlist'|'history'>('watchlist'),[selected,setSelected]=useState<Movie>();
  const show=useToast(),client=useQueryClient();
  const watchlist=useQuery({queryKey:['watchlist'],queryFn:()=>api<Movie[]>('/api/watchlist')});
  const history=useQuery({queryKey:['history'],queryFn:()=>api<HistoryItem[]>('/api/history')});
  function select(movie:Movie){setSelected(movie);void recordEvent(movie.id,'detail').catch(e=>show(e.message));}
  async function remove(id:number){try{client.setQueryData(['history'],await api<HistoryItem[]>(`/api/history/${id}`,{method:'DELETE'}));}catch(e){show((e as Error).message);}}
  const list=tab==='watchlist'?watchlist:history;
  return <section><h1>Thư viện của tôi</h1>
    <div className="tabs" role="tablist"><button role="tab" aria-selected={tab==='watchlist'} className={tab==='watchlist'?'primary':''} onClick={()=>setTab('watchlist')}>Xem sau ({watchlist.data?.length??'…'})</button><button role="tab" aria-selected={tab==='history'} className={tab==='history'?'primary':''} onClick={()=>setTab('history')}>Lịch sử xem ({history.data?.length??'…'})</button></div>
    {list.isPending&&<p role="status">Đang tải…</p>}{list.error&&<p role="alert">{list.error.message}</p>}
    {tab==='watchlist'&&watchlist.data&&(watchlist.data.length?<div className="movie-grid">{watchlist.data.map(m=><MovieCard key={m.id} movie={m} onSelect={select}/>)}</div>:<p className="muted">Chưa có phim nào. Bấm “+ Xem sau” ở trang chi tiết phim để lưu lại.</p>)}
    {tab==='history'&&history.data&&(history.data.length?<div className="movie-grid">{history.data.map(h=><div key={h.movie.id} className="history-item"><MovieCard movie={h.movie} onSelect={select}/><small className="muted">Xem {h.views} lần · {new Date(h.last_viewed_at).toLocaleDateString('vi-VN')}</small><button aria-label={`Xóa ${displayTitle(h.movie.title)} khỏi lịch sử`} onClick={()=>void remove(h.movie.id)}>Xóa</button></div>)}</div>:<p className="muted">Bạn chưa xem phim nào.</p>)}
    {selected&&<MovieModal movie={selected} onClose={()=>setSelected(undefined)} onSelect={select}/>}
  </section>;
}
