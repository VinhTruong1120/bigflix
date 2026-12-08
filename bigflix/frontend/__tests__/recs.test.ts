import { expect, test } from 'vitest';
import { mergeRecs } from '../lib/recs';
import type { Movie } from '../lib/types';
const a: Movie = {id:1,title:'A',year:null,genres:[],tmdb_id:null,poster_url:null,avg_rating:3,n_ratings:1};
test('mergeRecs_marks_new_ids_highlighted', () => {
  const result = mergeRecs([a],{items:[a,{...a,id:2}],top_genres:[],source:'stream',updated_at:null});
  expect(result.items.map(m => m.isNew)).toEqual([false,true]);
  expect(result.items.map(m => m.id)).toEqual([1,2]);
});
