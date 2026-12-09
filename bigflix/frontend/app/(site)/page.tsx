'use client';
import { displayTitle } from '../../lib/title';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, get } from '../../lib/api';
import type { Catalog, Movie } from '../../lib/types';
import { recordEvent } from '../../lib/events';
import { MovieCard } from '../../components/MovieCard';
import { MovieModal } from '../../components/MovieModal';
import { HeroCarousel } from '../../components/HeroCarousel';
import { RecsRow } from '../../components/RecsRow';
import { useToast } from '../../components/ToastHost';
function GenreRow({genre,onSelect}:{genre:string;onSelect:(movie:Movie)=>void}) {
  const query=useQuery({queryKey:['genre',genre],queryFn:()=>api<Catalog>(`/api/movies?genre=${encodeURIComponent(genre)}&limit=12`)});
  return <section><h2>{genre}</h2>{query.error&&<p role="alert">{query.error.message}</p>}<div className="movie-row">{query.data?.items.map(m=><MovieCard key={m.id} movie={m} onSelect={onSelect}/>)}</div></section>;
}
export default function Browse() {
  const [search,setSearch]=useState(''),[genre,setGenre]=useState(''),[sort,setSort]=useState('popular'),[offset,setOffset]=useState(0),[selected,setSelected]=useState<Movie>();
  const show=useToast();
  const genres=useQuery({queryKey:['genres'],queryFn:()=>get('/api/genres')});
  const movies=useQuery({queryKey:['movies',search,genre,sort,offset],queryFn:()=>api<Catalog>(`/api/movies?${new URLSearchParams({q:search,genre,sort,offset:String(offset),limit:'24'})}`)});
  const free=useQuery({queryKey:['free'],queryFn:()=>api<Catalog>('/api/movies?free=true&limit=20')});
  const popular=useQuery({queryKey:['popular'],queryFn:()=>api<Catalog>('/api/movies?limit=12')});
  function select(movie:Movie){setSelected(movie);void recordEvent(movie.id,'detail').catch(e=>show(e.message));}
  const heroes=(popular.data?.items??[]).filter(m=>m.poster_url).slice(0,6);
  return <>{heroes.length>0&&<HeroCarousel movies={heroes} onSelect={select}/>}
    <RecsRow onSelect={select}/>
    {free.data&&free.data.items.length>0&&<section id="free"><div className="section-head"><h2>Phim miễn phí</h2><span className="badge">Xem trọn vẹn · giấy phép mở</span></div><p className="muted">Các phim thuộc phạm vi công cộng hoặc cấp phép Creative Commons, phát qua Internet Archive, không giới hạn lượt xem.</p><div className="movie-row">{free.data.items.map(m=><MovieCard key={m.id} movie={m} onSelect={select}/>)}</div></section>}
    <section><div className="section-head"><h2>Khám phá kho phim</h2><span className="muted">{movies.data?.total.toLocaleString('vi-VN')??'…'} phim</span></div><div className="filters"><input type="search" aria-label="Tìm phim" placeholder="Tìm phim: Saw, Conjuring…" value={search} onChange={e=>{setSearch(e.target.value);setOffset(0);}}/><select aria-label="Thể loại" value={genre} onChange={e=>{setGenre(e.target.value);setOffset(0);}}><option value="">Tất cả thể loại</option>{genres.data?.map(g=><option key={g.name} value={g.name}>{g.name} ({g.count})</option>)}</select><select aria-label="Sắp xếp" value={sort} onChange={e=>{setSort(e.target.value);setOffset(0);}}><option value="popular">Phổ biến</option><option value="rating">Điểm đánh giá</option><option value="year">Năm phát hành</option></select></div>
    {movies.isPending&&<p role="status">Đang tải phim…</p>}{movies.error&&<p role="alert">{movies.error.message} <button onClick={()=>void movies.refetch()}>Thử lại</button></p>}{movies.data?.total===0&&<p>Không tìm thấy phim phù hợp.</p>}<div className="movie-grid">{movies.data?.items.map(m=><MovieCard key={m.id} movie={m} onSelect={select}/>)}</div><div className="pagination"><button disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-24))}>← Trước</button><span>Trang {offset/24+1}</span><button disabled={!movies.data||offset+24>=movies.data.total} onClick={()=>setOffset(offset+24)}>Sau →</button></div></section>
    {!search&&!genre&&genres.data?.filter(g=>['Horror','Action','Comedy'].includes(g.name)).map(g=><GenreRow key={g.name} genre={g.name} onSelect={select}/>)}
    {selected&&<MovieModal movie={selected} onClose={()=>setSelected(undefined)} onSelect={select}/>}</>;
}
