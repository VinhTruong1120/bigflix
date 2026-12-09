'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError, setToken } from '../lib/api';
import type { Login } from '../lib/types';
export function AuthForm({register=false}:{register?:boolean}) {
  const [error,setError]=useState(''),[busy,setBusy]=useState(false);
  const router=useRouter(),client=useQueryClient();
  async function submit(e:React.FormEvent<HTMLFormElement>) {
    e.preventDefault();setBusy(true);setError('');
    const data=new FormData(e.currentTarget);const body=JSON.stringify({username:data.get('username'),password:data.get('password')});
    try {
      if(register) {await api('/api/auth/register',{method:'POST',body},()=>{});router.push('/login');}
      else {const result=await api<Login>('/api/auth/login',{method:'POST',body},()=>{});setToken(result.access_token);client.clear();router.push('/');}
    } catch(err) {setError(err instanceof ApiError&&err.status===401?'Tên đăng nhập hoặc mật khẩu không đúng.':(err as Error).message);} finally {setBusy(false);}
  }
  return <main className="auth"><Link href="/welcome" className="brand">BigFlix</Link><form onSubmit={submit}><span className="eyebrow">KHÁM PHÁ THEO CÁCH CỦA BẠN</span><h1>{register?'Tạo tài khoản':'Chào mừng trở lại'}</h1><p className="muted">Điện ảnh và những đề xuất dành riêng cho bạn.</p><label>Tên đăng nhập<input name="username" autoComplete="username" required maxLength={80}/></label><label>Mật khẩu<input name="password" type="password" autoComplete={register?'new-password':'current-password'} minLength={register?6:1} required/></label>{error&&<p role="alert">{error}</p>}<button className="primary" disabled={busy}>{busy?'Đang xử lý…':register?'Đăng ký':'Đăng nhập'}</button><p><Link href={register?'/login':'/register'}>{register?'Đã có tài khoản? Đăng nhập':'Chưa có tài khoản? Đăng ký'}</Link></p></form></main>;
}
