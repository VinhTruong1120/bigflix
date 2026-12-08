import { describe, expect, it } from 'vitest';
import { offsetRate } from '../lib/offsetRate';
import type { Offsets } from '../lib/types';
const sample = (rows: number[][], rec = 0): Offsets => ({ts: 0, groups: [], topics: {'movie-events': rows.map(([partition,end_offset])=>({partition,end_offset})), recommendations: [{partition:0,end_offset:rec}]}});
describe('offsetRate', () => {
 it('sums increases across partitions independently for both topics',()=>expect(offsetRate(sample([[0,10],[1,20]],5),sample([[1,27],[0,13]],9))).toEqual({'movie-events':10,recommendations:4}));
 it('returns zero for unchanged offsets',()=>expect(offsetRate(sample([[0,10]]),sample([[0,10]]))['movie-events']).toBe(0));
 it('clamps recreated partition offsets to zero',()=>expect(offsetRate(sample([[0,10],[1,20]]),sample([[0,2],[1,23]]))['movie-events']).toBe(3));
 it('ignores missing and newly observed partitions',()=>expect(offsetRate(sample([[0,10],[1,20]]),sample([[1,24],[2,100]]))['movie-events']).toBe(4));
});
