'use client';
import React from 'react';
import type { Movie } from '../lib/types';
/** Decorative, endlessly moving posters. 'wall' = vertical columns scrolling in opposite directions; 'strip' = one horizontal marquee. */
export function PosterWall({movies,variant='wall'}:{movies:Movie[];variant?:'wall'|'strip'}) {
  const posters=movies.filter(m=>m.poster_url);
  if(!posters.length) return null;
  const columns=variant==='wall'?4:1;
  const groups=Array.from({length:columns},(_,c)=>posters.filter((_,i)=>i%columns===c)).filter(g=>g.length);
  return <div className={`poster-${variant}`} aria-hidden="true" data-testid={`poster-${variant}`}>
    {groups.map((group,c)=><div key={c} className={`poster-track ${c%2?'reverse':''}`} style={{'--dur':`${(variant==='wall'?46:70)+c*9}s`} as React.CSSProperties}>
      {[...group,...group].map((m,i)=><img key={`${m.id}-${i}`} src={m.poster_url!} alt="" loading="lazy" draggable={false}/>)}
    </div>)}
  </div>;
}
