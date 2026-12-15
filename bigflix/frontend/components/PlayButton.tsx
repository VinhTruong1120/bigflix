'use client';
import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import Link from 'next/link';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '../lib/api';
import { displayTitle } from '../lib/title';
import type { Movie, PlayOut } from '../lib/types';
import { useToast } from './ToastHost';
export function PlayButton({movie,label='▶ Xem',primary=true,onOpenChange}:{movie:Movie;label?:string;primary?:boolean;onOpenChange?:(open:boolean)=>void}) {
  const [busy,setBusy]=useState(false),[result,setResult]=useState<PlayOut>(),[blocked,setBlocked]=useState('');
  const dialogRef=useRef<HTMLDialogElement>(null);
  const show=useToast(),client=useQueryClient();
  const hasPlayer=!!(result&&(result.stream||result.trailer));
  useEffect(()=>{onOpenChange?.(hasPlayer);return ()=>onOpenChange?.(false);},[hasPlayer,onOpenChange]);
  useEffect(()=>{
    const el=dialogRef.current;
    if(!hasPlayer||!el) return;
    if(typeof el.showModal==='function'){if(!el.open) el.showModal();}
    else el.setAttribute('open','');
    return ()=>{if(typeof el.close==='function'&&el.open) el.close(); else el.removeAttribute('open');};
  },[hasPlayer]);
  async function play() {
    setBusy(true);setBlocked('');
    try {
      const out=await api<PlayOut>(`/api/movies/${movie.id}/play`,{method:'POST'});
      void client.invalidateQueries({queryKey:['subscription']});void client.invalidateQueries({queryKey:['history']});
      if(out.stream||out.trailer) setResult(out); else show(`Đã ghi nhận lượt xem: ${displayTitle(movie.title)} (chưa có trailer)`);
    } catch(e) {
      const error=e as Error&{status?:number};
      if(error.status===402) setBlocked(error.message); else show(error.message);
    } finally {setBusy(false);}
  }
  const overlay=hasPlayer&&result?<dialog ref={dialogRef} className="player-dialog" aria-label={`${result.stream?'Phim':'Trailer'} ${displayTitle(movie.title)}`} onCancel={e=>{e.preventDefault();setResult(undefined);}} onClick={e=>{if(e.target===e.currentTarget) setResult(undefined);}}>
      <div className="player-box"><button className="close" onClick={()=>setResult(undefined)} aria-label="Đóng trình phát">✕</button>
        <h3>{displayTitle(movie.title)}{result.stream?' — Phim đầy đủ (miễn phí)':` — ${result.trailer?.name}`}</h3>
        <div className="player-frame">{result.stream
          ?<iframe src={result.stream.embed_url} title={`Phim ${displayTitle(movie.title)}`} allow="fullscreen; picture-in-picture" allowFullScreen/>
          :<iframe src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(result.trailer!.key)}?autoplay=1&rel=0`} title={result.trailer!.name} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen/>}</div>
        {result.stream
          ?<p className="muted license">Giấy phép: <strong>{result.stream.license}</strong> · {result.stream.credit} · <a href={result.stream.source_url} target="_blank" rel="noopener noreferrer">Nguồn trên Internet Archive</a></p>
          :<p className="muted">{result.subscription.plays_limit===null?`Gói ${result.subscription.plan_name}: xem không giới hạn`:`Gói ${result.subscription.plan_name}: đã dùng ${result.subscription.plays_used}/${result.subscription.plays_limit} lượt tháng này`}</p>}
      </div></dialog>:null;
  return <>
    <button className={primary?'primary':''} disabled={busy} onClick={()=>void play()}>{label}</button>
    {blocked&&<p role="alert" className="paywall">{blocked} <Link href="/billing">Nâng cấp gói →</Link></p>}
    {overlay&&(typeof document!=='undefined'?createPortal(overlay,document.body):overlay)}
  </>;
}
