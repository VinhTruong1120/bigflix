import {expect,it} from 'vitest';
import {pipelineMatcher} from '../components/pipelineModel';
const watch={ts:1000,user_id:'u1',movie_id:1,title:'A',partition:0,offset:1};
const rec={ts:2000,source_ts:1100,user_id:'u1',latency_ms:900,top_genres:[],movie_ids:[]};
it('matches nearest watch softly, ignores orphan rec',()=>{const p=pipelineMatcher([],watch,1000);expect(pipelineMatcher(p,rec,2000)[0].rec).toEqual(rec);expect(pipelineMatcher(p,{...rec,user_id:'u2'},2000)[0].rec).toBeUndefined();});
it('expires after 15s and caps at 20',()=>{expect(pipelineMatcher([{watch}],null,16001)[0].expired).toBe(true);let p=[] as ReturnType<typeof pipelineMatcher>;for(let i=0;i<25;i++)p=pipelineMatcher(p,{...watch,offset:i},1000);expect(p).toHaveLength(20);expect(p[0].watch.offset).toBe(5);});
