import { API_BASE } from './api';
import type { Recs, WatchEvent } from './types';
export function openStream<T>(path:string,event:string|string[],token:string,onData:(data:T)=>void,onStatus?:(status:string)=>void):()=>void {
  let stopped=false, attempt=0, source:EventSource|undefined, timer:ReturnType<typeof setTimeout>|undefined;
  const connect=()=> {
    if(stopped) return;
    source=new EventSource(`${API_BASE}${path}?token=${encodeURIComponent(token)}`);
    source.onopen=()=> {attempt=0;onStatus?.('Đã kết nối');};
    for(const name of typeof event==='string'?[event]:event) source.addEventListener(name,raw=> {try {onData((typeof event==='string'?JSON.parse((raw as MessageEvent).data):{type:name,data:JSON.parse((raw as MessageEvent).data)}) as T);} catch { /* Ignore malformed events; retain the last good data. */ }});
    source.onerror=()=> {source?.close();onStatus?.('Mất kết nối · đang thử lại'); if(!stopped) timer=setTimeout(connect,Math.min(1000*2**attempt++,30000));};
  };
  connect();
  return ()=> {stopped=true;clearTimeout(timer);source?.close();};
}
export const openRecsStream=(token:string,onRecs:(recs:Recs)=>void)=>openStream('/api/recommendations/stream','recommendations',token,onRecs);
export const openOpsStream=(token:string,onWatch:(event:WatchEvent)=>void,onStatus?:(status:string)=>void)=>openStream('/api/ops/events/stream','watch',token,onWatch,onStatus);

export type PipelineMessage = {type:'watch';data:import('./types').PipelineWatch}|{type:'rec';data:import('./types').PipelineRec}|{type:'batch';data:import('./types').Batch}|{type:'health';data:import('./types').HealthEvent};
export const openPipelineStream=(token:string,onData:(message:PipelineMessage)=>void,onStatus?:(status:string)=>void)=>openStream('/api/ops/pipeline/stream',['watch','rec','batch','health'],token,onData,onStatus);
