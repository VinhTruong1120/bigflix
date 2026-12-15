import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import { fileURLToPath } from 'node:url';

function parseCsv(text) {
  const rows=[];let row=[],field='',quoted=false;
  for(let i=0;i<text.length;i++) {
    const c=text[i];
    if(c==='"') {if(quoted&&text[i+1]==='"'){field+='"';i++;}else quoted=!quoted;}
    else if(c===','&&!quoted){row.push(field);field='';}
    else if(c==='\n'&&!quoted){row.push(field.replace(/\r$/,''));rows.push(row);row=[];field='';}
    else field+=c;
  }
  if(field||row.length){row.push(field.replace(/\r$/,''));rows.push(row);}
  const headers=rows.shift();return rows.filter(r=>r.length===headers.length).map(r=>Object.fromEntries(headers.map((h,i)=>[h,r[i]])));
}
const hash=(password,salt)=>scryptSync(password,salt,32);
export async function createMockServer() {
  const fixtures=Object.fromEntries(await Promise.all(['namenode_info','fsnamesystem_state','spark_master','spark_applications','spark_executors'].map(async name=>[name,JSON.parse(await readFile(new URL(`../../../docs/agents/samples/${name}.json`,import.meta.url),'utf8'))])));
  const rows=parseCsv(await readFile(new URL('../../../bigdata/data/processed/catalog.csv',import.meta.url),'utf8'));
  const movies=rows.map(r=>({id:Number(r.movieId),title:r.title,year:r.year?Number(r.year):null,genres:r.genres_str.split('|').filter(Boolean),tmdb_id:r.tmdbId?Number(r.tmdbId):null,poster_url:null,avg_rating:Number(r.avg_rating),n_ratings:Number(r.n_ratings)}));
  const popular=[...movies].sort((a,b)=>b.n_ratings-a.n_ratings||b.avg_rating-a.avg_rating);
  const byId=new Map(movies.map(m=>[m.id,m]));
  const genreCounts=new Map();for(const m of movies)for(const g of m.genres)genreCounts.set(g,(genreCounts.get(g)||0)+1);
  const users=[],tokens=new Map(),states=new Map(),events=[],subscribers=new Set();
  function addUser(username,password,is_admin=false) {const salt=randomBytes(16).toString('hex');const user={id:users.length+1,username,password:hash(password,salt),salt,is_admin};users.push(user);return user;}
  if(process.env.ADMIN_USERNAME&&process.env.ADMIN_PASSWORD)addUser(process.env.ADMIN_USERNAME,process.env.ADMIN_PASSWORD,true);
  function recs(user) {
    const state=states.get(user.id);
    return state?{items:movies.filter(m=>m.genres.includes('Horror')&&!state.watched.has(m.id)).sort((a,b)=>b.avg_rating-a.avg_rating).slice(0,10),top_genres:[{genre:'Horror',score:state.watched.size}],source:'stream',updated_at:state.updated_at}:{items:popular.slice(0,10),top_genres:[],source:'popular',updated_at:null};
  }
  function emit(topic,userId,data) {for(const s of subscribers)if(s.topic===topic&&(topic==='watch'||s.userId===userId))s.res.write(`event: ${topic}\ndata: ${JSON.stringify(data)}\n\n`);}
  const nodes=[...Array.from({length:3},(_,i)=>({id:`kafka-broker-${i+1}`,system:'kafka',role:'broker',host:`mock-kafka-${i+1}`})),...Array.from({length:3},(_,i)=>({id:`zk-node${i+1}`,system:'zookeeper',role:i?'follower':'leader',host:`mock-zk-${i+1}`})),{id:'spark-master',system:'spark',role:'master',host:'mock-master'},...Array.from({length:2},(_,i)=>({id:`spark-worker-${i+1}`,system:'spark',role:'worker',host:`mock-worker-${i+1}`})),{id:'hdfs-namenode',system:'hdfs',role:'namenode',host:'mock-namenode'},...Array.from({length:2},(_,i)=>({id:`hdfs-datanode-${i+1}`,system:'hdfs',role:'datanode',host:`mock-datanode-${i+1}`})),{id:'postgres',system:'postgres',role:'database',host:'mock-postgres'}].map(n=>({...n,status:'up',detail:{}}));
  const batches=[],samples=[];
  const health=()=>({ts:Date.now(),overall:nodes.some(n=>nodes.filter(m=>m.system===n.system).every(m=>m.status==='down'))?'down':nodes.some(n=>n.status!=='up')?'degraded':'ok',nodes});
  const pipeline=(type,data)=>{for(const sub of subscribers)if(sub.topic==='pipeline')sub.res.write(`event: ${type}\ndata: ${JSON.stringify(data)}\n\n`);};
  function tick(userId){
    const movie=movies[events.length%movies.length],ts=Date.now();
    const watch={ts,user_id:userId,movie_id:movie.id,title:movie.title,partition:events.length%3,offset:events.length};
    events.push(watch);if(events.length>1000)events.shift();pipeline('watch',watch);
    const timer=setTimeout(()=>{if(nodes.filter(n=>n.system==='spark'||n.system==='kafka').some(n=>n.status==='down'))return;
      const rec={ts:Date.now(),user_id:userId,source_ts:ts,latency_ms:Date.now()-ts,top_genres:[{genre:movie.genres[0],score:1}],movie_ids:[movie.id]};
      samples.push({ts:rec.ts,latency_ms:rec.latency_ms});if(samples.length>200)samples.shift();pipeline('rec',rec);
      const batch={ts:rec.ts,batch_id:batches.length?batches.at(-1).batch_id+1:0,num_input_rows:1,input_rows_per_sec:0.5,processed_rows_per_sec:1,batch_duration_ms:rec.latency_ms,state_rows:events.length};batches.push(batch);if(batches.length>60)batches.shift();pipeline('batch',batch);
    },2200);timer.unref();
  }
  const server=http.createServer(async(req,res)=>{
    res.setHeader('Access-Control-Allow-Origin','http://localhost:3000');
    res.setHeader('Access-Control-Allow-Headers','Authorization, Content-Type');
    res.setHeader('Access-Control-Allow-Methods','GET, POST, OPTIONS');
    res.setHeader('Access-Control-Expose-Headers','X-BigFlix-Mock');
    res.setHeader('X-BigFlix-Mock','true');
    const send=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data));};
    if(req.method==='OPTIONS'){res.writeHead(204);res.end();return;}
    const url=new URL(req.url,'http://localhost');const path=url.pathname;
    let body={};
    if(req.method==='POST') {
      try{let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>65536){send(413,{detail:'Request too large'});return;}}body=JSON.parse(raw||'{}');if(!body||typeof body!=='object')throw Error();}
      catch{send(422,{detail:'Invalid JSON body'});return;}
    }
    if(path==='/api/health'&&req.method==='GET'){send(200,{status:'ok',db:true});return;}
    if(path==='/api/auth/register'&&req.method==='POST') {
      if(typeof body.username!=='string'||!body.username.trim()||typeof body.password!=='string'||body.password.length<6){send(422,{detail:'Username required; password must contain at least 6 characters'});return;}
      if(users.some(u=>u.username===body.username)){send(409,{detail:'Username already exists'});return;}
      const user=addUser(body.username,body.password);send(201,{id:user.id,username:user.username});return;
    }
    if(path==='/api/auth/login'&&req.method==='POST') {
      const user=users.find(u=>u.username===body.username);
      if(!user||typeof body.password!=='string'||!timingSafeEqual(user.password,hash(body.password,user.salt))){send(401,{detail:'Invalid credentials'});return;}
      const token=randomBytes(24).toString('hex');tokens.set(token,{user,expires:Date.now()+12*3600000});send(200,{access_token:token,token_type:'bearer'});return;
    }
    const token=req.headers.authorization?.replace(/^Bearer /,'')||url.searchParams.get('token');
    const session=tokens.get(token);const user=session?.expires>Date.now()?session.user:null;
    const isOps=path.startsWith('/api/ops/');
    if(path==='/api/me'||path==='/api/events'||path.startsWith('/api/recommendations')||isOps) {
      if(!user){send(401,{detail:'Missing or expired token'});return;}
      if(isOps&&!user.is_admin){send(403,{detail:'Admin access required'});return;}
    }
    if(path.startsWith('/__mock/node/')&&req.method==='POST'){
      if(!user?.is_admin){send(403,{detail:'Admin access required'});return;}
      const [, , ,id,status]=path.split('/');const n=nodes.find(n=>n.id===id);
      if(!n||!['up','down'].includes(status)){send(404,{detail:'Unknown node or status'});return;}
      const from=n.status;n.status=status;pipeline('health',{ts:Date.now(),changes:from===status?[]:[{id,from,to:status}],nodes});send(200,health());return;
    }
    if(path==='/api/ops/health'){send(200,health());return;}
    if(path==='/api/ops/kafka/offsets'){send(200,{ts:Date.now(),topics:Object.fromEntries(['movie-events','recommendations'].map(topic=>[topic,[0,1,2].map(partition=>({partition,end_offset:events.filter(e=>e.partition===partition).length}))])),groups:[{group:'bigflix-be',lag:0}]});return;}
    if(path==='/api/ops/stream/batches'){send(200,{running:!!batches.length&&Date.now()-batches.at(-1).ts<60000,last_seen_ts:batches.at(-1)?.ts??null,items:batches.slice(-Number(url.searchParams.get('limit')||60))});return;}
    if(path==='/api/ops/latency'){const sorted=samples.map(s=>s.latency_ms).sort((a,b)=>a-b);send(200,{count:samples.length,p50_ms:sorted[Math.floor(sorted.length*.5)]??null,p95_ms:sorted[Math.floor(sorted.length*.95)]??null,max_ms:sorted.at(-1)??null,samples});return;}
    if(path==='/api/ops/hdfs'){send(200,{reachable:true,namenode:{state:'active',used_bytes:fixtures.namenode_info.beans[0].Used,capacity_bytes:fixtures.namenode_info.beans[0].Total,files:fixtures.fsnamesystem_state.beans[0].FilesTotal,blocks:fixtures.fsnamesystem_state.beans[0].BlocksTotal},datanodes:nodes.filter(n=>n.role==='datanode').map(n=>({host:n.host,state:n.status,used_bytes:512,capacity_bytes:4096}))});return;}
    if(path==='/api/ops/pipeline/stream'){
      res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-cache','Connection':'keep-alive'});
      res.write(`event: health\ndata: ${JSON.stringify({ts:Date.now(),changes:[],nodes})}\n\n`);
      const sub={topic:'pipeline',res};subscribers.add(sub);
      const timer=setInterval(()=>tick(user.id),4000),beat=setInterval(()=>res.write(': heartbeat\n\n'),15000);
      res.on('close',()=>{clearInterval(timer);clearInterval(beat);subscribers.delete(sub);});return;
    }
    if(path==='/api/me'&&req.method==='GET'){send(200,{id:user.id,username:user.username,is_admin:user.is_admin});return;}
    if(path==='/api/genres'&&req.method==='GET'){send(200,[...genreCounts].map(([name,count])=>({name,count})).sort((a,b)=>a.name.localeCompare(b.name)));return;}
    if(path==='/api/movies'&&req.method==='GET') {
      const q=(url.searchParams.get('q')||'').toLowerCase(),genre=url.searchParams.get('genre'),sort=url.searchParams.get('sort')||'popular';
      const limit=Number(url.searchParams.get('limit')||24),offset=Number(url.searchParams.get('offset')||0);
      if(!['popular','rating','year'].includes(sort)||!Number.isInteger(limit)||limit<1||limit>100||!Number.isInteger(offset)||offset<0){send(422,{detail:'Invalid catalog query'});return;}
      const tokens=q.trim().split(/\s+/).filter(Boolean).slice(0,8);
      const filtered=movies.filter(m=>(!tokens.length||tokens.every(t=>m.title.toLowerCase().includes(t)))&&(!genre||m.genres.includes(genre))).sort((a,b)=>sort==='rating'?b.avg_rating-a.avg_rating:sort==='year'?(b.year||0)-(a.year||0):b.n_ratings-a.n_ratings||b.avg_rating-a.avg_rating);
      send(200,{items:filtered.slice(offset,offset+limit),total:filtered.length});return;
    }
    if(/^\/api\/movies\/\d+$/.test(path)&&req.method==='GET'){const movie=byId.get(Number(path.split('/').pop()));send(movie?200:404,movie||{detail:'Movie not found'});return;}
    if(path==='/api/events'&&req.method==='POST') {
      if(!Number.isInteger(body.movie_id)||!['view','detail'].includes(body.action)){send(422,{detail:'Invalid movie_id or action'});return;}
      const movie=byId.get(body.movie_id);if(!movie){send(404,{detail:'Movie not found'});return;}
      const event={ts:new Date().toISOString(),user_id:user.id,movie_id:movie.id,title:movie.title,partition:0,offset:events.length};events.push(event);emit('watch',user.id,event);
      if(movie.genres.includes('Horror')) {
        const state=states.get(user.id)||{watched:new Set()};state.watched.add(movie.id);state.updated_at=event.ts;states.set(user.id,state);
        const timer=setTimeout(()=>emit('recommendations',user.id,recs(user)),600);timer.unref();
      }
      send(202,{event_id:events.length});return;
    }
    if(path==='/api/recommendations'&&req.method==='GET'){send(200,recs(user));return;}
    if((path==='/api/recommendations/stream'||path==='/api/ops/events/stream')&&req.method==='GET') {
      res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-cache','Connection':'keep-alive'});res.write(': mock stream — mô phỏng\n\n');
      const topic=isOps?'watch':'recommendations';const sub={topic,userId:user.id,res};subscribers.add(sub);
      if(topic==='recommendations')res.write(`event: recommendations\ndata: ${JSON.stringify(recs(user))}\n\n`);
      const beat=setInterval(()=>res.write(': heartbeat\n\n'),15000);
      const fake=topic==='watch'?setInterval(()=>{
        const movie=movies[events.length%movies.length];const event={ts:new Date().toISOString(),user_id:user.id,movie_id:movie.id,title:movie.title,partition:0,offset:events.length};events.push(event);emit('watch',user.id,event);
      },5000):null;
      res.on('close',()=>{clearInterval(beat);if(fake)clearInterval(fake);subscribers.delete(sub);});return;
    }
    if(path==='/api/ops/kafka'&&req.method==='GET'){send(200,{reachable:true,brokers:nodes.filter(n=>n.system==='kafka'&&n.status==='up').map((n,i)=>({id:Number(n.id.at(-1)),host:n.host,port:9092,is_controller:i===0,leader_partitions:1})),topics:['movie-events','recommendations'].map(name=>({name,partitions:[{id:0,leader:1,replicas:[1],isr:[1]}]}))});return;}
    if(path==='/api/ops/zookeeper'&&req.method==='GET'){send(200,{reachable:true,nodes:nodes.filter(n=>n.system==='zookeeper'&&n.status==='up').map(n=>({host:n.host,mode:n.role,connections:1,avg_latency_ms:2}))});return;}
    if(path==='/api/ops/spark'&&req.method==='GET'){send(200,{reachable:true,driver_reachable:true,app_uptime_s:fixtures.spark_applications[0].attempts[0].duration/1000,executors:fixtures.spark_executors.map(e=>({id:e.id,host:e.hostPort,active_tasks:e.activeTasks,completed_tasks:e.completedTasks,memory_used_mb:e.memoryUsed/1048576,memory_total_mb:e.maxMemory/1048576,gc_ms:e.totalGCTime})),status:'ALIVE',workers:nodes.filter(n=>n.role==='worker').map((n,i)=>({host:n.host,state:n.status,cores:fixtures.spark_master.workers[i].cores,memory_mb:fixtures.spark_master.workers[i].memory})),apps:[{name:'mock-streaming',state:'RUNNING',cores:1}]});return;}
    if(path==='/api/ops/metrics'&&req.method==='GET') {
      const now=Math.floor(Date.now()/60000)*60000;
      const per_minute=Array.from({length:20},(_,i)=>{const start=now-(19-i)*60000;return {ts:new Date(start).toISOString(),count:events.filter(e=>{const t=typeof e.ts==='number'?e.ts:Date.parse(e.ts);return t>=start&&t<start+60000;}).length};});
      const weighted=new Map();for(const m of movies)for(const g of m.genres)weighted.set(g,(weighted.get(g)||0)+m.n_ratings);
      send(200,{als:{rmse:0.8151,mae:0.6232,rank:12,max_iter:8,reg:0.1,n_users:133891,n_movies:movies.length,n_train:21383431,n_test:2379315,train_seconds:78.5,benchmarks:[{id:'global_mean',name:'Global Mean (μ)',rmse:1.0552,mae:0.8375,is_primary:false},{id:'movie_mean',name:'Movie Mean (μᵢ)',rmse:0.9536,mae:0.7374,is_primary:false},{id:'user_item_bias',name:'User + Movie Bias (μ + bᵤ + bᵢ)',rmse:0.8518,mae:0.649,is_primary:false},{id:'als',name:'Spark ALS (rank=12, reg=0.1)',rmse:0.8151,mae:0.6232,is_primary:true}]},events:{total:events.length,per_minute},genre_distribution:[...weighted].map(([genre,count])=>({genre,count})).sort((a,b)=>b.count-a.count)});return;
    }
    send(404,{detail:'Route not found'});
  });
  return server;
}
if(process.argv[1]&&fileURLToPath(import.meta.url)===process.argv[1]) {
  const server=await createMockServer();const port=Number(process.env.MOCK_PORT||8000);
  server.listen(port,'127.0.0.1',()=>console.log(`BigFlix MOCK (mô phỏng) http://localhost:${port} — catalog.csv loaded; admin credentials from environment only`));
}
