import type { Offsets } from './types';
export const offsetTopics = ['movie-events', 'recommendations'] as const;
// A partition without a previous sample has no measurable delta yet.
export function offsetRate(previous: Offsets, current: Offsets): Record<string, number> {
 return Object.fromEntries(offsetTopics.map(topic => {
  const before = new Map((previous.topics[topic] ?? []).map(p => [p.partition, p.end_offset]));
  return [topic, (current.topics[topic] ?? []).reduce((sum, p) => {
   const old = before.get(p.partition);
   return sum + (old === undefined ? 0 : Math.max(0, p.end_offset - old));
  }, 0)];
 }));
}
