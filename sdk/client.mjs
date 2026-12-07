/** A real Codex-chat client of the same AgentDesktops MCP endpoint. */
import { spawn } from 'node:child_process';
import { createHash, createHmac, randomUUID, timingSafeEqual } from 'node:crypto';
import { readFile, writeFile, mkdir, rename, unlink } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { StringDecoder } from 'node:string_decoder';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const hash=value=>createHash('sha256').update(value).digest('hex');
async function json(path) {try{return JSON.parse(await readFile(path,'utf8'));}catch(e){if(e.code==='ENOENT')return null;throw e;}}

function stdio(config) {
  const child=spawn(config.command,config.args||[],{cwd:config.cwd||root,windowsHide:true,stdio:['pipe','pipe','pipe']});
  let serial=0,buffer='',stderr='',closed=false;
  const pending=new Map();
  const decoder=new StringDecoder('utf8');
  function fail(error){for(const p of pending.values()){clearTimeout(p.timer);p.reject(error);}pending.clear();}
  child.on('error',fail);
  child.stdin.on('error',fail);
  child.on('exit',()=>{closed=true;fail(new Error('AgentDesktops MCP client exited; inspect the job before retrying'));});
  child.stderr.on('data',data=>{stderr=(stderr+data.toString()).slice(-4000);});
  child.stdout.on('data',data=>{
    buffer+=decoder.write(data);
    if(Buffer.byteLength(buffer)>32_000_000){fail(new Error('MCP response exceeded its bound'));child.kill();return;}
    let index;
    while((index=buffer.indexOf('\n'))>=0){
      const line=buffer.slice(0,index);buffer=buffer.slice(index+1);
      try {const response=JSON.parse(line),p=pending.get(response.id);if(!p)continue;
        pending.delete(response.id);clearTimeout(p.timer);
        response.error?p.reject(new Error(response.error.message)):p.resolve(response.result);
      }catch(error){fail(error);child.kill();return;}
    }
  });
  function send(message){if(closed)throw new Error('AgentDesktops client is closed');child.stdin.write(JSON.stringify(message)+'\n');}
  function request(method,params){return new Promise((resolve,reject)=>{
    const id=++serial;
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error('MCP deadline expired; action delivery is uncertain. Observe before retrying.'));},75_000);
    pending.set(id,{resolve,reject,timer});
    try{send({jsonrpc:'2.0',id,method,params});}catch(error){clearTimeout(timer);pending.delete(id);reject(error);}
  });}
  return {request,notify:send,close:async()=>{if(closed)return;child.stdin.end();await new Promise(resolve=>{const timer=setTimeout(()=>{child.kill();resolve();},5000);child.once('exit',()=>{clearTimeout(timer);resolve();});});}};
}

async function mailbox(config) {
  const secret=await readFile(join(config.stateDir,'broker.key'));
  if(secret.length!==32)throw new Error('Invalid local broker key');
  const directory=config.exchangeDir||resolve(root,'../../Documents/Codex/.agentdesktops-exchange');
  await mkdir(directory,{recursive:true});
  let serial=0,closed=false;
  const sign=body=>createHmac('sha256',secret).update(body).digest('hex');
  return {
    async request(method,params){
      if(closed)throw new Error('AgentDesktops client is closed');
      const nonce=randomUUID().replaceAll('-',''),base=join(directory,nonce);
      const body=JSON.stringify({time:Date.now()/1000,nonce,request:{jsonrpc:'2.0',id:++serial,method,params}});
      await writeFile(base+'.tmp',JSON.stringify({body,mac:sign(body)}),{flag:'wx'});
      await rename(base+'.tmp',base+'.request');
      const deadline=Date.now()+75_000;
      while(Date.now()<deadline){
        let response;
        try {response=await readFile(base+'.response','utf8');}catch(error){if(error.code!=='ENOENT')throw error;}
        if(response){
          if(Buffer.byteLength(response)>32_000_000)throw new Error('Local response exceeded its bound');
          const envelope=JSON.parse(response);
          if(typeof envelope.body!=='string'||typeof envelope.mac!=='string'||envelope.mac.length!==64||!timingSafeEqual(Buffer.from(envelope.mac),Buffer.from(sign(envelope.body))))throw new Error('Invalid broker response signature');
          const message=JSON.parse(envelope.body);
          await unlink(base+'.response');
          if(message.error)throw new Error(message.error.message);
          return message.result;
        }
        await new Promise(resolve=>setTimeout(resolve,60));
      }
      throw new Error('Broker deadline expired; action delivery is uncertain. Start/inspect the service and observe before retrying.');
    },notify(){},async close(){closed=true;},
  };
}

export async function saveImages(result, directory) {
  if(typeof directory!=='string'||!directory.trim())throw new Error('Supply a screenshot directory');
  await mkdir(directory,{recursive:true});
  const paths=[];
  for(const block of result.content||[]) {
    if(block.type!=='image')continue;
    if(block.mimeType!=='image/png')throw new Error('Only PNG screenshots are supported');
    const bytes=Buffer.from(block.data,'base64');
    if(!bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])))throw new Error('Invalid PNG screenshot');
    const path=join(resolve(directory),'agentdesktops-'+randomUUID()+'.png');
    await writeFile(path,bytes,{flag:'wx'});paths.push(path);
  }
  return paths;
}

export async function connect(context, options={}) {
  if(typeof context?.threadId!=='string'||!context.threadId.trim())throw new Error('A stable Codex threadId is required');
  const config=options.command?options:await json(join(root,'sdk','runtime.json'));
  if(!config?.command)throw new Error('Run the AgentDesktops registration/installer to configure its client');
  const transport=options.command?stdio(config):await mailbox(config);
  const request=transport.request;
  try {
    const initialized=await request('initialize',{protocolVersion:'2024-11-05',capabilities:{},clientInfo:{name:'AgentDesktops-Codex',version:'0.2.0'}});
    if(initialized.serverInfo?.name!=='AgentDesktops')throw new Error('Unexpected MCP server identity');
    transport.notify({jsonrpc:'2.0',method:'notifications/initialized'});
  }catch(error){await transport.close();throw error;}
  async function call(arguments_){
    const result=await request('tools/call',{name:'agent_desktop',arguments:arguments_,_meta:{threadId:context.threadId}});
    return result;
  }
  return {
    call,
    saveImages,
    async job({key,label}) {
      if(typeof key!=='string'||!key||key.length>100)throw new Error('Supply a stable work key of 1–100 characters');
      let record=null;
      const activity='chat-'+hash(context.threadId+'\0'+key).slice(0,40);
      let queue=Promise.resolve();
      async function perform(operation,args={}) {
        const run=async()=>{
          const result=await call({...args,operation,work_key:key,...(record?.lease?{lease:record.lease}:{}),...(operation==='launch'?{label}: {})});
          const detail=result.structuredContent;
          if(detail?.job?.lease){
            record={activity:detail.job.activity,lease:detail.job.lease,label:detail.job.label};
          }
          if(result.isError){const error=new Error(detail?.error||result.content?.find(x=>x.type==='text')?.text||'Desktop operation failed');error.result=result;throw error;}
          if(operation==='release')record=null;
          return result;
        };
        const result=queue.then(run,run);queue=result.catch(()=>{});return result;
      }
      const job={get activity(){return record?.activity||activity;}};
      for(const operation of ['launch','observe','click','move','type','key','scroll','drag','set_value','secondary_action','pause','resume','release'])
        job[operation]=args=>perform(operation,args);
      return job;
    },
    close:transport.close,
  };
}
