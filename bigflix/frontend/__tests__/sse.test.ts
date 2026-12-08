import { expect, test, vi } from 'vitest';
import { openRecsStream } from '../lib/sse';
test('reconnects_after_error', () => {
  vi.useFakeTimers();
  const instances: FakeSource[] = [];
  class FakeSource {
    onerror: (() => void) | null = null;
    onopen: (() => void) | null = null;
    close = vi.fn();
    addEventListener = vi.fn();
    constructor(public url: string) {instances.push(this);}
  }
  vi.stubGlobal('EventSource', FakeSource);
  const callback = vi.fn();
  const stop = openRecsStream('a b',callback);
  expect(instances[0].url).toContain('token=a%20b');
  const listener = instances[0].addEventListener.mock.calls[0][1] as (e: {data:string}) => void;
  listener({data:'bad json'});
  expect(callback).not.toHaveBeenCalled();
  instances[0].onerror?.();
  expect(instances[0].close).toHaveBeenCalledOnce();
  vi.advanceTimersByTime(1000);
  expect(instances).toHaveLength(2);
  stop();
  vi.advanceTimersByTime(60000);
  expect(instances).toHaveLength(2);
  expect(instances[1].close).toHaveBeenCalledOnce();
  vi.useRealTimers(); vi.unstubAllGlobals();
});

test('pipeline dispatches four named events and closes on unmount',async()=>{
 const {openPipelineStream}=await import('../lib/sse');
 const handlers=new Map<string,(event:{data:string})=>void>();
 const close=vi.fn();
 class Source {onopen=null;onerror=null;close=close;addEventListener(name:string,fn:(event:{data:string})=>void){handlers.set(name,fn);}}
 vi.stubGlobal('EventSource',Source);
 const callback=vi.fn(),stop=openPipelineStream('token',callback);
 for(const type of ['watch','rec','batch','health']){handlers.get(type)?.({data:'{"ts":1}'});expect(callback).toHaveBeenLastCalledWith({type,data:{ts:1}});}
 stop();expect(close).toHaveBeenCalledOnce();vi.unstubAllGlobals();
});
