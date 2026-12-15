'use client';
import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { get, getToken } from '../../../lib/api';
import { openPipelineStream } from '../../../lib/sse';
import type { PipelineWatch,PipelineRec,Stamp,Health,Endpoints } from '../../../lib/types';
import { epoch,eps,healthLog,overall,pipelineMatcher,type Particle } from '../../../components/pipelineModel';
import PipelineDiagram from '../../../components/PipelineDiagram';
import { EngagementPanel } from '../../../components/EngagementPanel';
import { ModelEvalPanel } from '../../../components/ModelEvalPanel';
import { PipelineChart } from '../../../charts/PipelineCharts';
import { formatDuration, formatBytes, formatMs, formatMB, formatRate, formatInt } from '../../../lib/format';
import { offsetRate, offsetTopics } from '../../../lib/offsetRate';
const time=(ts:Stamp)=>new Date(epoch(ts)).toLocaleTimeString('vi-VN');
const empty='chưa có dữ liệu';
function useOps<K extends keyof Endpoints>(path:K,interval=3000){const q=useQuery({queryKey:[path],queryFn:()=>get(path),refetchInterval:interval});const failed=q.isError||(q.data&&'reachable' in Object(q.data)&&(q.data as {reachable?:boolean}).reachable===false);return {...q,isError:!!failed,data:failed?undefined:q.data};}
export default function Dashboard(){
 const health=useOps('/api/ops/health'),kafka=useOps('/api/ops/kafka'),zk=useOps('/api/ops/zookeeper'),spark=useOps('/api/ops/spark'),hdfs=useOps('/api/ops/hdfs'),metrics=useOps('/api/ops/metrics'),latency=useOps('/api/ops/latency'),batches=useOps('/api/ops/stream/batches'),offsets=useOps('/api/ops/kafka/offsets',2000);
 const cache=useQueryClient();
 const [watches,setWatches]=useState<PipelineWatch[]>([]),[recs,setRecs]=useState<PipelineRec[]>([]),[particles,setParticles]=useState<Particle[]>([]),[times,setTimes]=useState<number[]>([]),[now,setNow]=useState(Date.now()),[status,setStatus]=useState('Đang kết nối…'),[logs,setLogs]=useState<ReturnType<typeof healthLog>>([]),[epsHistory,setEpsHistory]=useState<Record<string,unknown>[]>([]),[offsetHistory,setOffsetHistory]=useState<Record<string,unknown>[]>([]);
 useEffect(()=>{const timer=setInterval(()=>{const t=Date.now();setNow(t);setParticles(p=>pipelineMatcher(p,null,t));setTimes(p=>p.filter(x=>x>t-10000));},1000);return()=>clearInterval(timer);},[]);
 useEffect(()=>{if(watches.length)setEpsHistory(p=>[...p,{label:time(now),value:eps(times,now)}].slice(-60));},[now]);
 const previousOffsets=useRef<Endpoints['/api/ops/kafka/offsets'] | undefined>(undefined);
 useEffect(()=>{
  const data=offsets.data;
  if(!data){previousOffsets.current=undefined;setOffsetHistory([]);return;}
  const previous=previousOffsets.current;
  if(previous)setOffsetHistory(p=>[...p,{label:time(data.ts),...offsetRate(previous,data)}].slice(-60));
  previousOffsets.current=data;
 },[offsets.data,offsets.dataUpdatedAt]);
 useEffect(()=>{const token=getToken();if(!token)return;return openPipelineStream(token,message=>{
 const t=Date.now();
 if(message.type==='watch'){setWatches(p=>[message.data,...p].slice(0,30));setTimes(p=>[...p.filter(x=>x>t-10000),epoch(message.data.ts)].slice(-10000));setParticles(p=>pipelineMatcher(p,message.data,t));}
 if(message.type==='rec'){setRecs(p=>[message.data,...p].slice(0,30));setParticles(p=>pipelineMatcher(p,message.data,t));void cache.invalidateQueries({queryKey:['/api/ops/latency']});}
 if(message.type==='batch')cache.setQueryData<Endpoints['/api/ops/stream/batches']>(['/api/ops/stream/batches'],old=>({running:true,last_seen_ts:message.data.ts,items:[...(old?.items??[]).filter(b=>b.batch_id!==message.data.batch_id),message.data].slice(-60)}));
 if(message.type==='health'){const e=message.data;cache.setQueryData<Health>(['/api/ops/health'],old=>({...old,ts:e.ts,nodes:e.nodes,overall:e.nodes.length&&e.nodes.some(n=>e.nodes.filter(m=>m.system===n.system).every(m=>m.status==='down'))?'down':e.nodes.some(n=>n.status!=='up')?'degraded':'ok'}));setLogs(p=>[...healthLog(e.changes,e.ts).reverse(),...p].slice(0,100));}
 },setStatus);},[cache]);
 const nodes=health.data?.nodes??[],latest=batches.data?.items.at(-1);
 const err=(q:{isError:boolean})=>q.isError?<p role="alert">không kết nối được</p>:null;
 const histogram=latency.data?.samples.reduce<Record<string,number>>((acc,s)=>{const bin=Math.floor(s.latency_ms/1000)*1000;acc[bin]=(acc[bin]??0)+1;return acc;},{})??{};
 function details(id:string,host:string,system:string){
 if(nodes.find(n=>n.id===id)?.status==='down')return empty;
 if(system==='kafka'){const b=kafka.data?.brokers.find(b=>`kafka-broker-${b.id}`===id||b.host===host);return b?`${formatInt(b.leader_partitions)} leader partition · ${b.is_controller?'controller':'broker'}`:empty;}
 if(system==='zookeeper'){const n=zk.data?.nodes.find(n=>n.host===host);return n?`${n.mode} · ${formatInt(n.connections)} kết nối · ${formatMs(n.avg_latency_ms)}`:empty;}
 if(system==='spark'){const w=spark.data?.workers.find(w=>w.host===host);return `${w?`${formatInt(w.cores)} core · ${formatMB(w.memory_mb)}` : spark.data?.status??empty} · uptime ${formatDuration(spark.data?.app_uptime_s)}`;}
 const d=hdfs.data?.datanodes.find(d=>d.host===host);return d?`${formatBytes(d.used_bytes)} / ${formatBytes(d.capacity_bytes)}`:hdfs.data?.namenode?`${formatBytes(hdfs.data.namenode.used_bytes)} / ${formatBytes(hdfs.data.namenode.capacity_bytes)}`:empty;
 }
 return <><span className="eyebrow">BIG DATA · VẬN HÀNH</span><h1>Giám sát hệ thống</h1><p>{status} · <span style={{color:health.data?overall(health.data.overall):undefined}}>{health.data?.overall??empty}</span></p>
 <div className="stats"><div className="stat">Sự kiện / giây · 10 s<strong className={watches.length?undefined:"empty-value"}>{watches.length?formatRate(eps(times,now)):empty}</strong></div><div className="stat">Độ trễ p50 / p95{err(latency)}<strong className={latency.data?.count?undefined:"empty-value"}>{latency.data?.count?`${formatMs(latency.data.p50_ms)} / ${formatMs(latency.data.p95_ms)}`:empty}</strong></div><div className="stat">Batch Spark mới nhất{err(batches)}<strong className={latest?undefined:"empty-value"}>{latest?`#${formatInt(latest.batch_id)} · ${formatMs(latest.batch_duration_ms)}`:empty}</strong></div><div className="stat">Tổng sự kiện{err(metrics)}<strong className={metrics.data?.events.total==null?"empty-value":undefined}>{metrics.data?.events.total==null?empty:formatInt(metrics.data.events.total)}</strong></div></div>
 <div className="dashboard-grid"><section className="panel wide"><h2>Luồng xử lý trực tiếp</h2>{err(health)}<PipelineDiagram particles={particles} nodes={nodes} now={now}/></section>
 {(['kafka','zookeeper','spark','hdfs'] as const).map((system,i)=><section className="panel" key={system}><h2>Apache {['Kafka','ZooKeeper','Spark','HDFS'][i]}</h2>{err([kafka,zk,spark,hdfs][i])}{err(health)}{!nodes.some(n=>n.system===system)&&<p>{empty}</p>}{nodes.filter(n=>n.system===system).map(n=><div className="node" key={n.id}><div className="node-heading"><span style={{color:n.status==='up'?'var(--status-ok)':n.status==='down'?'var(--status-warn-text)':'var(--accent-amber)'}}>●</span><strong>{n.id}</strong><span>{n.role}</span><span style={{color:n.status==='up'?'var(--status-ok)':'var(--status-warn-text)'}}>{n.status}{n.status==='down'?' · ngừng hoạt động':''}</span></div><p>{n.host} · {details(n.id,n.host,system)}</p></div>)}{system==='spark'&&!!spark.data?.executors?.length&&<div className="executors"><h3>Executor</h3>{spark.data.executors.map(e=><p key={e.id}>Executor {e.id} · {e.host} · {formatInt(e.active_tasks)} tác vụ · RAM {formatRate(e.memory_used_mb)} / {formatMB(e.memory_total_mb)}</p>)}</div>}</section>)}
 <section className="panel"><h2>Sự kiện / giây</h2><PipelineChart data={epsHistory} series={[{key:'value',label:'Sự kiện / giây',format:formatRate}]}/></section>
 <section className="panel"><h2>Batch Spark</h2>{err(batches)}<PipelineChart data={(batches.data?.items??[]).map(b=>({...b,label:`#${formatInt(b.batch_id)}`}))} series={[{key:'batch_duration_ms',label:'Thời gian',bar:true,format:formatMs},{key:'num_input_rows',label:'Dòng đầu vào'}]}/></section>
 <section className="panel"><h2>Tin nhắn Kafka · mỗi 2 giây</h2>{err(offsets)}<PipelineChart data={offsetHistory} yLabel="tin nhắn / 2 giây" sharedAxis series={offsetTopics.map(topic=>({key:topic,label:topic}))}/></section>
 <section className="panel"><h2>Phân bố độ trễ end-to-end</h2>{err(latency)}<PipelineChart data={Object.entries(histogram).sort((a,b)=>Number(a[0])-Number(b[0])).map(([label,value])=>({label:`${formatMs(Number(label))}–${formatMs(Number(label)+1000)}`,value}))} series={[{key:'value',label:'Số đề xuất',bar:true}]}/></section>
 <section className="panel"><h2>Sự kiện watch · 30 gần nhất</h2><div className="table-scroll"><table><thead><tr>{['Giờ','User','Phim','Partition','Offset'].map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{watches.map((w,i)=><tr key={i}><td>{time(w.ts)}</td><td>{w.user_id}</td><td>{w.title}</td><td>{formatInt(w.partition)}</td><td>{formatInt(w.offset)}</td></tr>)}</tbody></table>{!watches.length&&<p>{empty}</p>}</div></section>
 <section className="panel"><h2>Đề xuất rec · 30 gần nhất</h2><div className="table-scroll"><table><thead><tr>{['Giờ','User','Top thể loại','Độ trễ'].map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{recs.map((r,i)=><tr key={i}><td>{time(r.ts)}</td><td>{r.user_id}</td><td>{r.top_genres.map(g=>`${g.genre} ${formatRate(g.score)}`).join(', ')||empty}</td><td>{formatMs(r.latency_ms)}</td></tr>)}</tbody></table>{!recs.length&&<p>{empty}</p>}</div></section>
 <ModelEvalPanel als={metrics.data?.als} isError={metrics.isError}/>
 <EngagementPanel/>
 <section className="panel wide"><h2>Nhật ký trạng thái node</h2><ul className="event-log" aria-live="polite" role="log">{logs.length?logs.map((l,i)=><li key={i}>{l.text}</li>):<li>{empty}</li>}</ul></section></div></>;
}
