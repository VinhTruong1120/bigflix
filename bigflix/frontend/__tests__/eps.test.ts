import {expect,it} from 'vitest';
import {eps} from '../components/pipelineModel';
it('counts only last ten seconds, excluding future timestamps',()=>{expect(eps([0,1,9999,10000,10001],10000)).toBe(.3);expect(eps([],10000)).toBe(0);});
