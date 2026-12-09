'use client';
import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, get } from '../lib/api';
import type { Comment, CommentPage } from '../lib/types';
import { MovieRating } from './MovieActions';
import { useToast } from './ToastHost';
const PAGE = 10, MAX = 1000;
export function Comments({movieId}:{movieId:number}) {
  const [limit,setLimit]=useState(PAGE),[body,setBody]=useState(''),[busy,setBusy]=useState(false);
  const client=useQueryClient(),show=useToast();
  const key=['comments',movieId,limit];
  const me=useQuery({queryKey:['me'],queryFn:()=>get('/api/me')});
  const list=useQuery({queryKey:key,queryFn:()=>api<CommentPage>(`/api/movies/${movieId}/comments?limit=${limit}`),placeholderData:prev=>prev});
  const refresh=()=>client.invalidateQueries({queryKey:['comments',movieId]});
  async function submit(e:React.FormEvent) {
    e.preventDefault();if(!body.trim())return;setBusy(true);
    try {await api<Comment>(`/api/movies/${movieId}/comments`,{method:'POST',body:JSON.stringify({body})});setBody('');await refresh();}
    catch(err) {show((err as Error).message);}
    finally {setBusy(false);}
  }
  async function remove(id:number) {
    try {await api(`/api/comments/${id}`,{method:'DELETE'});await refresh();}
    catch(err) {show((err as Error).message);}
  }
  const data=list.data;
  return <section className="comments" aria-label="Bình luận"><h3>Bình luận{data?` (${data.total})`:''}</h3>
    <MovieRating movieId={movieId}/>
    <form onSubmit={e=>void submit(e)}><label className="sr-only" htmlFor={`comment-${movieId}`}>Viết bình luận</label>
      <textarea id={`comment-${movieId}`} value={body} maxLength={MAX} rows={3} placeholder="Chia sẻ cảm nhận của bạn về bộ phim…" onChange={e=>setBody(e.target.value)}/>
      <div className="actions"><button className="primary" disabled={busy||!body.trim()}>Đăng bình luận</button><small className="muted">{body.length}/{MAX}</small></div></form>
    {list.error&&<p role="alert">{list.error.message}</p>}
    {data&&!data.items.length&&<p className="muted">Chưa có bình luận nào. Hãy là người đầu tiên!</p>}
    <ul className="comment-list">{data?.items.map(c=><li key={c.id}><div className="comment-head"><strong>{c.username}</strong>{c.rating&&<span className="comment-rating" role="img" aria-label={`${c.rating} sao`}>{'★'.repeat(c.rating)}<span className="off">{'★'.repeat(5-c.rating)}</span></span>}{c.reaction&&<span className="comment-reaction" role="img" aria-label={c.reaction==='like'?'Thích':'Không thích'}>{c.reaction==='like'?'👍':'👎'}</span>}<small className="muted">{new Date(c.created_at).toLocaleString('vi-VN')}</small>{(c.mine||me.data?.is_admin)&&<button className="link" aria-label={`Xóa bình luận của ${c.username}`} onClick={()=>void remove(c.id)}>Xóa</button>}</div><p className="comment-body">{c.body}</p></li>)}</ul>
    {data&&data.total>data.items.length&&<button onClick={()=>setLimit(limit+PAGE)}>Xem thêm bình luận ({data.total-data.items.length})</button>}
  </section>;
}
