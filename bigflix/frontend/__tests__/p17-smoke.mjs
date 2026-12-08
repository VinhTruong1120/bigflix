import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {createMockServer} from '../mock/server.mjs';
process.env.ADMIN_USERNAME='p17-admin';process.env.ADMIN_PASSWORD=randomBytes(20).toString('hex');
const server=await createMockServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));
const base=`http://127.0.0.1:${server.address().port}`;
let token;
async function call(path,body){const res=await fetch(base+path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{})},...(body?{body:JSON.stringify(body)}:{})});assert.equal(res.status,200);return res.json();}
const abort=new AbortController();
try{
 token=(await call('/api/auth/login',{username:process.env.ADMIN_USERNAME,password:process.env.ADMIN_PASSWORD})).access_token;
 const response=await fetch(`${base}/api/ops/pipeline/stream?token=${token}`,{signal:abort.signal});
 const reader=response.body.getReader();let buffer='';
 const receive=async(type)=>{while(!buffer.includes(`event: ${type}\n`)){const {value}=await reader.read();buffer+=new TextDecoder().decode(value);}assert.ok(buffer.includes(`event: ${type}\n`));buffer='';};
 await receive('health');console.log('PASS initial health, authenticated SSE');
 const down=await call('/__mock/node/kafka-broker-2/down',{});assert.equal(down.overall,'degraded');await receive('health');
 assert.equal(down.nodes.find(n=>n.id==='kafka-broker-2').status,'down');
 const up=await call('/__mock/node/kafka-broker-2/up',{});assert.equal(up.overall,'ok');await receive('health');console.log('PASS node down/up and health SSE');
 await receive('watch');await receive('rec');
 const batches=await call('/api/ops/stream/batches');assert.ok(batches.items.length);const latency=await call('/api/ops/latency');assert.ok(latency.count);console.log('PASS watch, rec, batch snapshot and latency');
 const health=await call('/api/ops/health');assert.equal(health.nodes.length,13);
 for(const route of ['kafka/offsets','hdfs','spark','kafka','zookeeper'])await call('/api/ops/'+route);
 console.log('PASS all snapshots and 13 expected nodes; sample fixtures loaded');
}finally{abort.abort();server.closeAllConnections();await new Promise(r=>server.close(r));}
