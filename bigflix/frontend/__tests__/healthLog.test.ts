import {expect,it} from 'vitest';
import {healthLog} from '../components/pipelineModel';
it('formats changes and supports newest first',()=>{const a=healthLog([{id:'node',from:'up',to:'down'}],1000),b=healthLog([{id:'node',from:'down',to:'up'}],2000);expect([...b,...a].map(l=>l.ts)).toEqual([2000,1000]);expect(a[0].text).toContain('node: up → down');expect(healthLog([],1)).toEqual([]);});
