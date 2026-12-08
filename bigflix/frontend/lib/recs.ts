import type { Movie, Recs } from './types';
export function mergeRecs(prev:Movie[],next:Recs):{items:(Movie & {isNew:boolean})[]} {
  const ids = new Set(prev.map(m=>m.id));
  return {items:next.items.map(m=>({...m,isNew:!ids.has(m.id)}))};
}
