'use client';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, PieChart, Pie, Cell, Legend } from 'recharts';
import type { Metrics } from '../lib/types';
import { formatInt } from '../lib/format';
const colors=['#2dd4bf','#f6b94c','#60a5fa','#a78bfa','#34d399','#f472b6','#38bdf8','#818cf8'];
export function EventsChart({data}:{data:Metrics['events']['per_minute']}) {
  if(!data.length)return <p className="muted">Chưa có dữ liệu sự kiện theo phút.</p>;
  return <div className="chart" role="img" aria-label="Số sự kiện mỗi phút"><ResponsiveContainer width="100%" height="100%"><LineChart data={data}><CartesianGrid stroke="#29334a"/><XAxis dataKey="ts" tickFormatter={v=>new Date(v).toLocaleTimeString('vi-VN',{hour:'2-digit',minute:'2-digit'})} stroke="#9aa4b8"/><YAxis tickFormatter={formatInt} allowDecimals={false} stroke="#9aa4b8"/><Tooltip formatter={value=>formatInt(typeof value==='number'?value:NaN)} contentStyle={{background:'#1b2130',borderColor:'#29334a'}}/><Line type="monotone" dataKey="count" name="Sự kiện / phút" stroke="#f6b94c" strokeWidth={2} dot={false} isAnimationActive={false}/></LineChart></ResponsiveContainer></div>;
}
export function GenresChart({data}:{data:Metrics['genre_distribution']}) {
  if(!data.length)return <p className="muted">Chưa có phân bố thể loại.</p>;
  return <div className="chart" role="img" aria-label="Phân bố thể loại"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={data} dataKey="count" nameKey="genre" innerRadius={55} outerRadius={90} isAnimationActive={false}>{data.map((g,i)=><Cell key={g.genre} fill={colors[i%colors.length]}/>)}</Pie><Tooltip formatter={value=>formatInt(typeof value==='number'?value:NaN)} contentStyle={{background:'#1b2130',borderColor:'#29334a',color:'#e6e9f0'}}/><Legend/></PieChart></ResponsiveContainer></div>;
}
