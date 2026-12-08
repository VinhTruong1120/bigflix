import type { PipelineWatch, PipelineRec, HealthChange, Overall } from '../lib/types';
export const epoch=(ts:number|string)=>typeof ts==='number'?ts:Date.parse(ts);
export type Particle={watch:PipelineWatch;rec?:PipelineRec;expired?:boolean};
export function pipelineMatcher(items:Particle[],event:PipelineWatch|PipelineRec|null,now:number):Particle[]{
  let next:Particle[]=items.map(p=>({...p,expired:!p.rec&&now-epoch(p.watch.ts)>15000}));
  if(event&&'source_ts' in event){
    const candidates=next.filter(p=>!p.rec&&!p.expired&&String(p.watch.user_id)===String(event.user_id)&&Math.abs(epoch(p.watch.ts)-epoch(event.source_ts))<=1000);
    const match=candidates.sort((a,b)=>Math.abs(epoch(a.watch.ts)-epoch(event.source_ts))-Math.abs(epoch(b.watch.ts)-epoch(event.source_ts)))[0];
    if(match) next=next.map(p=>p===match?{...p,rec:event}:p);
  }else if(event) next.push({watch:event});
  return next.filter(p=>now-epoch(p.rec?.ts??p.watch.ts)<(p.rec?6000:18000)).slice(-20);
}
export const eps=(times:number[],now:number)=>times.filter(t=>t>now-10000&&t<=now).length/10;
export const healthLog=(changes:HealthChange[],ts:number|string)=>changes.map(c=>({ ...c,ts, text:`${new Date(epoch(ts)).toLocaleTimeString('vi-VN')} ${c.id}: ${c.from} → ${c.to}`}));
export const overall=(value:Overall)=>({ok:'var(--status-ok)',degraded:'var(--accent-amber)',down:'var(--status-warn-text)'}[value]);
