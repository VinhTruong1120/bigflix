'use client';
import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { api, getToken } from '../../lib/api';
import type { Catalog } from '../../lib/types';
import { PosterWall } from '../../components/PosterWall';
const FEATURES=[
  {icon:'⚡',title:'Gợi ý theo thời gian thực',text:'Mỗi lượt xem được xử lý qua Kafka và Spark Streaming. Danh sách “Đề xuất cho bạn” cập nhật chỉ sau vài giây.'},
  {icon:'🎬',title:'Phim miễn phí hợp pháp',text:'Xem trọn vẹn các phim cấp phép mở và phạm vi công cộng, kèm trailer cho hàng nghìn phim khác.'},
  {icon:'💬',title:'Đánh giá và bình luận',text:'Chấm sao, thích hoặc không thích, lưu danh sách xem sau và trò chuyện cùng cộng đồng.'},
];
export default function Welcome() {
  const [loggedIn,setLoggedIn]=useState(false);
  useEffect(()=>setLoggedIn(!!getToken()),[]);
  const top=useQuery({queryKey:['welcome-posters'],queryFn:()=>api<Catalog>('/api/movies?limit=48&sort=popular'),retry:false});
  const free=useQuery({queryKey:['welcome-free'],queryFn:()=>api<Catalog>('/api/movies?free=true&limit=12'),retry:false});
  const movies=top.data?.items??[];
  return <div className="landing">
    <header className="landing-bar"><Link className="brand" href="/welcome"><span>B</span> BigFlix</Link><div className="actions">{loggedIn?<Link className="button primary" href="/">Vào xem phim</Link>:<><Link className="button" href="/login">Đăng nhập</Link><Link className="button primary" href="/register">Đăng ký</Link></>}</div></header>
    <section className="landing-hero"><PosterWall movies={movies}/><div className="landing-shade"/>
      <div className="landing-copy"><span className="eyebrow">HỆ THỐNG GỢI Ý PHIM THỜI GIAN THỰC</span>
        <h1>Mỗi lượt xem,<br/>một đề xuất mới dành cho bạn.</h1>
        <p>Khám phá 5.000 phim từ bộ dữ liệu MovieLens 25M. BigFlix học sở thích của bạn ngay khi bạn bấm xem, nhờ nền tảng Big Data kết hợp mô hình ALS và xử lý luồng.</p>
        <div className="actions">{loggedIn?<Link className="button primary big" href="/">Vào xem phim</Link>:<><Link className="button primary big" href="/register">Bắt đầu miễn phí</Link><Link className="button big" href="/login">Tôi đã có tài khoản</Link></>}</div>
        <p className="muted small">Không cần thẻ thanh toán · Gói Miễn phí xem 5 phim mỗi tháng · Phim miễn phí không giới hạn</p></div></section>
    <section className="landing-features">{FEATURES.map(f=><div className="feature" key={f.title}><span className="feature-icon" aria-hidden="true">{f.icon}</span><h2>{f.title}</h2><p className="muted">{f.text}</p></div>)}</section>
    {(free.data?.items.length??0)>0&&<section className="landing-strip"><div className="section-head"><h2>Phim miễn phí đang chờ bạn</h2><span className="badge">Giấy phép mở · xem trọn vẹn</span></div><PosterWall movies={free.data!.items} variant="strip"/></section>}
  </div>;
}
