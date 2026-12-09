'use client';
import React from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import type { MyState } from '../lib/types';
import { useToast } from './ToastHost';
function useMyState(movieId:number) {
  const client=useQueryClient(),show=useToast(),key=['mystate',movieId];
  const state=useQuery({queryKey:key,queryFn:()=>api<MyState>(`/api/movies/${movieId}/me`)});
  async function call(path:string,method:'PUT'|'DELETE',body?:object) {
    try {
      const next=await api<MyState>(path,{method,body:body?JSON.stringify(body):undefined});
      client.setQueryData(key,next);
      void client.invalidateQueries({queryKey:['watchlist']});
      void client.invalidateQueries({queryKey:['recommendations']}); // rating/like change the personalised row
      void client.invalidateQueries({queryKey:['comments',movieId]}); // comments show the author's stars/like
    } catch(e) {show((e as Error).message);}
  }
  return {state,call};
}
/** Star rating + like/dislike, shown together with the comment form. */
export function MovieRating({movieId}:{movieId:number}) {
  const {state,call}=useMyState(movieId),s=state.data;
  const rate=(n:number)=>call(`/api/movies/${movieId}/rating`,s?.rating===n?'DELETE':'PUT',s?.rating===n?undefined:{stars:n});
  const react=(kind:'like'|'dislike')=>call(`/api/movies/${movieId}/reaction`,s?.reaction===kind?'DELETE':'PUT',s?.reaction===kind?undefined:{kind});
  return <div className="movie-actions" aria-busy={state.isPending}>
    <div className="stars" role="group" aria-label="Chấm sao">{[1,2,3,4,5].map(n=><button key={n} className={`star ${s?.rating&&n<=s.rating?'on':''}`} aria-label={`${n} sao`} aria-pressed={s?.rating===n} disabled={!s} onClick={()=>void rate(n)}>★</button>)}</div>
    <button aria-pressed={s?.reaction==='like'} className={s?.reaction==='like'?'on':''} disabled={!s} onClick={()=>void react('like')}>👍 Thích</button>
    <button aria-pressed={s?.reaction==='dislike'} className={s?.reaction==='dislike'?'on':''} disabled={!s} onClick={()=>void react('dislike')}>👎 Không thích</button>
  </div>;
}
export function WatchlistButton({movieId}:{movieId:number}) {
  const {state,call}=useMyState(movieId),s=state.data;
  return <button aria-pressed={!!s?.in_watchlist} className={s?.in_watchlist?'on':''} disabled={!s} onClick={()=>void call(`/api/watchlist/${movieId}`,s?.in_watchlist?'DELETE':'PUT')}>{s?.in_watchlist?'✓ Đã trong danh sách':'+ Xem sau'}</button>;
}
