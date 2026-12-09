'use client';
import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../lib/api';
import type { Payment, Plan, Subscription } from '../../../lib/types';
import { useToast } from '../../../components/ToastHost';
const vnd=(n:number)=>n===0?'Miễn phí':`${n.toLocaleString('vi-VN')}đ / tháng`;
export default function Billing() {
  const client=useQueryClient(),show=useToast();
  const plans=useQuery({queryKey:['plans'],queryFn:()=>api<Plan[]>('/api/billing/plans')});
  const sub=useQuery({queryKey:['subscription'],queryFn:()=>api<Subscription>('/api/billing/subscription')});
  const payments=useQuery({queryKey:['payments'],queryFn:()=>api<Payment[]>('/api/billing/payments')});
  const [plan,setPlan]=useState(''),[card,setCard]=useState(''),[exp,setExp]=useState(''),[cvc,setCvc]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  async function pay(e:React.FormEvent) {
    e.preventDefault();setBusy(true);setError('');
    try {
      await api('/api/billing/checkout',{method:'POST',body:JSON.stringify({plan,card_number:card,exp,cvc})});
      show('Thanh toán giả lập thành công. Gói đã được kích hoạt.');setPlan('');setCard('');setExp('');setCvc('');
    } catch(err) {setError((err as Error).message);}
    finally {setBusy(false);void client.invalidateQueries({queryKey:['subscription']});void client.invalidateQueries({queryKey:['payments']});}
  }
  async function cancel() {
    try {await api('/api/billing/cancel',{method:'POST'});show('Đã hủy gói, bạn quay về gói Miễn phí.');void client.invalidateQueries({queryKey:['subscription']});}
    catch(err) {show((err as Error).message);}
  }
  const current=sub.data;
  return <section><h1>Gói thuê bao &amp; thanh toán</h1>
    <p className="notice" role="note">Đây là môi trường <strong>giả lập</strong>: không trừ tiền thật và không lưu số thẻ. Dùng thẻ thử <code>4242 4242 4242 4242</code>, hạn bất kỳ trong tương lai, CVC 3 số.</p>
    {current&&<p className="muted">Gói hiện tại: <strong>{current.plan_name}</strong>{current.expires_at&&` · hết hạn ${new Date(current.expires_at).toLocaleDateString('vi-VN')}`} · {current.plays_limit===null?'xem không giới hạn':`đã xem ${current.plays_used}/${current.plays_limit} phim tháng này`} {current.plan!=='free'&&<button onClick={()=>void cancel()}>Hủy gói</button>}</p>}
    <div className="plans">{plans.data?.map(p=><div key={p.id} className={`plan ${current?.plan===p.id?'current':''}`}><h2>{p.name}</h2><strong>{vnd(p.price_vnd)}</strong><ul>{p.features.map(f=><li key={f}>{f}</li>)}</ul>{p.price_vnd>0&&<button className="primary" onClick={()=>setPlan(p.id)}>{current?.plan===p.id?'Gia hạn':'Chọn gói'}</button>}{current?.plan===p.id&&<span className="badge">Đang dùng</span>}</div>)}</div>
    {plan&&<form className="checkout" onSubmit={e=>void pay(e)} aria-label="Thanh toán"><h2>Thanh toán gói {plans.data?.find(p=>p.id===plan)?.name}</h2>
      <label>Số thẻ<input inputMode="numeric" autoComplete="off" placeholder="4242 4242 4242 4242" value={card} onChange={e=>setCard(e.target.value)} required/></label>
      <div className="row"><label>Hết hạn (MM/YY)<input autoComplete="off" placeholder="12/30" value={exp} onChange={e=>setExp(e.target.value)} required/></label><label>CVC<input inputMode="numeric" autoComplete="off" placeholder="123" value={cvc} onChange={e=>setCvc(e.target.value)} required/></label></div>
      {error&&<p role="alert">{error}</p>}<div className="actions"><button className="primary" disabled={busy}>{busy?'Đang xử lý…':`Thanh toán ${plans.data?.find(p=>p.id===plan)?.price_vnd.toLocaleString('vi-VN')}đ`}</button><button type="button" onClick={()=>setPlan('')}>Hủy</button></div></form>}
    <h2>Lịch sử thanh toán</h2>
    {payments.data?.length?<div className="table-scroll"><table><thead><tr><th>Ngày</th><th>Gói</th><th>Số tiền</th><th>Thẻ</th><th>Trạng thái</th></tr></thead><tbody>{payments.data.map(p=><tr key={p.id}><td>{new Date(p.created_at).toLocaleString('vi-VN')}</td><td>{p.plan}</td><td>{p.amount_vnd.toLocaleString('vi-VN')}đ</td><td>•••• {p.card_last4}</td><td>{p.status==='succeeded'?'Thành công':'Bị từ chối'}</td></tr>)}</tbody></table></div>:<p className="muted">Chưa có giao dịch nào.</p>}
  </section>;
}
