import { api } from './api';
export function recordEvent(movie_id:number,action:'view'|'detail') {return api<{event_id:number}>('/api/events',{method:'POST',body:JSON.stringify({movie_id,action})});}
