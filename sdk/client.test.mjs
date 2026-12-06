import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm, writeFile, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

test('screenshots are written as binary files without shell command-line limits', async()=>{
  const {saveImages}=await import('./client.mjs');
  const dir=await mkdtemp(join(tmpdir(),'agent-desktops-images-'));
  const bytes=Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),Buffer.alloc(100000,120)]);
  try {
    const result={content:[{type:'image',mimeType:'image/png',data:bytes.toString('base64')}]};
    const [one]=await saveImages(result,dir),[two]=await saveImages(result,dir);
    assert.notEqual(one,two);assert.deepEqual(await readFile(one),bytes);
    await assert.rejects(saveImages({content:[{type:'image',mimeType:'image/png',data:'invalid'}]},dir),/Invalid PNG/);
  }finally{await rm(dir,{recursive:true,force:true});}
});

test('client retains its job lease across connections and separates chats', async () => {
  let module;
  await assert.doesNotReject(async () => { module = await import('./client.mjs'); });
  const dir = await mkdtemp(join(tmpdir(), 'agent-desktops-sdk-'));
  const stub = join(dir, 'server.mjs');
  await writeFile(stub, `import readline from 'node:readline';
for await (const line of readline.createInterface({input:process.stdin})) {
 const r=JSON.parse(line);if(!('id'in r))continue;
 let result={};
 if(r.method==='initialize')result={protocolVersion:'2024-11-05',serverInfo:{name:'AgentDesktops'}};
 if(r.method==='tools/call') {const a=r.params.arguments;
  const job={activity:r.params._meta.threadId+'-'+a.work_key,lease:a.lease||'test-control-lease',state:'running',label:a.label||'Test'};
  if(a.operation!=='launch'&&a.operation!=='observe'&&!a.lease)result={isError:true,structuredContent:{error:'Missing lease'}};
  else result={structuredContent:a.operation==='release'?{released:a.activity}:{job},content:[]};}
 console.log(JSON.stringify({jsonrpc:'2.0',id:r.id,result}));
}`);
  const options = {command:process.execPath,args:[stub],stateDir:dir};
  const clients=[];
  const create=async context=>{const client=await module.connect(context,options);clients.push(client);return client;};
  try {
    const first = await create({threadId:'chat-one'});
    const job = await first.job({key:'work',label:'Controllo fatture'});
    const created = await job.launch({executable:'test.exe'});
    const activity=created.structuredContent.job.activity;
    await first.close();
    const next = await create({threadId:'chat-one'});
    const retained = await next.job({key:'work',label:'Controllo fatture'});
    const seen=await retained.observe();
    assert.equal(seen.structuredContent.job.activity,activity);
    assert.equal(seen.structuredContent.job.lease,'test-control-lease');
    const other=await create({threadId:'chat-two'});
    const distinct=await other.job({key:'work',label:'Altro lavoro'});
    assert.notEqual(distinct.activity,activity);
    await retained.release(); await next.close(); await other.close();
    await assert.rejects(module.connect({},options),/threadId/);
  } finally {await Promise.allSettled(clients.map(client=>client.close()));await rm(dir,{recursive:true,force:true});}
});
