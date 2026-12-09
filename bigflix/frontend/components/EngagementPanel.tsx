'use client';
import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { get } from '../lib/api';
import { PipelineChart } from '../charts/PipelineCharts';
import { displayTitle } from '../lib/title';
import { formatInt } from '../lib/format';
const vnd=(n:number)=>`${new Intl.NumberFormat('vi-VN').format(n)} ₫`;
/** Business metrics from the user-behaviour tables (views, ratings, reactions, payments). */
export function EngagementPanel() {
  const q=useQuery({queryKey:['/api/ops/engagement'],queryFn:()=>get('/api/ops/engagement'),refetchInterval:10000});
  if(q.isError) return <section className="panel wide"><h2>Hành vi người dùng</h2><p role="alert">không kết nối được</p></section>;
  const d=q.data; if(!d) return <section className="panel wide"><h2>Hành vi người dùng</h2><p>Đang tải…</p></section>;
  const t=d.totals,cards:[string,string][]=[['Người dùng',formatInt(t.users)],['Lượt xem',formatInt(t.views)],['Lượt chấm sao',`${formatInt(t.ratings)} · TB ${t.avg_stars.toFixed(2)}★`],['Thích / Không thích',`${formatInt(t.likes)} / ${formatInt(t.dislikes)}`],['Bình luận',formatInt(t.comments)],['Xem sau',formatInt(t.watchlist)],['Thanh toán thành công',formatInt(t.payments)],['Doanh thu (mô phỏng)',vnd(t.revenue_vnd)]];
  return <>
    <section className="panel wide"><h2>Hành vi người dùng</h2><div className="stats engagement-stats">{cards.map(([k,v])=><div className="stat" key={k}>{k}<strong>{v}</strong></div>)}</div></section>
    <section className="panel"><h2>Lượt xem · 14 ngày</h2><PipelineChart data={d.views_per_day.map(x=>({label:x.day.slice(5),count:x.count}))} series={[{key:'count',label:'Lượt xem',bar:true}]}/></section>
    <section className="panel"><h2>Thể loại xem nhiều · 7 ngày</h2><PipelineChart data={d.top_genres.map(x=>({label:x.genre,views:x.views}))} series={[{key:'views',label:'Lượt xem',bar:true}]}/></section>
    <section className="panel"><h2>Phim hot · 7 ngày</h2>{d.top_movies.length?<ol className="top-list">{d.top_movies.map(m=><li key={m.id}><span>{displayTitle(m.title)}</span><strong>{formatInt(m.views)} lượt</strong></li>)}</ol>:<p>chưa có dữ liệu</p>}</section>
    <section className="panel"><h2>Gói đang hoạt động</h2>{d.plans.length?<ol className="top-list">{d.plans.map(p=><li key={p.plan}><span>{p.plan}</span><strong>{formatInt(p.users)} người</strong></li>)}</ol>:<p>chưa có dữ liệu</p>}</section>
  </>;
}
