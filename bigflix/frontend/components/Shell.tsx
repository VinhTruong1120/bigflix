'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { get, getToken, setToken } from '../lib/api';
export function Shell({children,admin=false}:{children:React.ReactNode;admin?:boolean}) {
  const [ready,setReady]=useState(false),[mock,setMock]=useState(false);
  const client=useQueryClient();
  useEffect(()=>{
    const notice=()=>setMock(true);window.addEventListener('bigflix-mock',notice);
    if(!getToken()) window.location.replace('/login'); else setReady(true);
    return ()=>window.removeEventListener('bigflix-mock',notice);
  },[]);
  const me=useQuery({queryKey:['me'],queryFn:()=>get('/api/me'),enabled:ready});
  return <><header className="topbar"><Link className="brand" href="/"><span>B</span> BigFlix</Link><nav><Link href="/#recommended">Đề xuất cho bạn</Link><Link href="/">Khám phá</Link>{me.data?.is_admin&&<Link href="/dashboard">Phân tích Big Data →</Link>}</nav><div className="account">{me.data?.username}<button onClick={()=>{setToken(null);client.clear();window.location.assign('/login');}}>Đăng xuất</button></div></header>{mock&&<div className="mock-banner" role="status">Môi trường mock — dữ liệu và luồng sự kiện mô phỏng</div>}<main>{!ready||me.isPending?<p>Đang xác thực…</p>:me.error?<p role="alert">{me.error.message}</p>:admin&&!me.data.is_admin?<section><h1>Không có quyền truy cập</h1><p>Dashboard chỉ dành cho quản trị viên.</p><Link href="/">Về trang phim</Link></section>:children}</main></>;
}
