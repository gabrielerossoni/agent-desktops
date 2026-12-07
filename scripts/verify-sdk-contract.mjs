/** Optional qualification against the real public SDK. No API key, model or network call. */
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createComputerDriver } from '../sdk/computer-driver.mjs';

const {ComputerToolset}=await import(pathToFileURL(resolve(process.argv[2]||'.tools/api-sdk-check/node_modules/openai/helpers/computer.mjs')).href);
const png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aCFsAAAAASUVORK5CYII=';
const effects=[];let serial=0;
const job={async observe(){return {structuredContent:{window:123,observation_id:'frame-'+(++serial)},content:[{type:'image',mimeType:'image/png',data:png}]};}};
for(const name of ['click','type','key','scroll','drag','move'])job[name]=async args=>{effects.push([name,args]);return {structuredContent:{window:123}};};
const helper=new ComputerToolset(createComputerDriver({job}));
const call={id:'local-contract',call_id:'local-contract',type:'computer_call',status:'completed',actions:[{type:'click',button:'left',x:0,y:0},{type:'type',text:'fixture'}],pending_safety_checks:[]};
let reached=false;
await assert.rejects(helper.execute({...call,pending_safety_checks:[{id:'controlled-check',code:'test',message:'Decline this local test'}]},
  {approveSafetyChecks:()=>{reached=true;return false;}}),/safety|approv|declin/i);
assert.equal(reached,true);assert.equal(effects.length,0);
const result=await helper.execute(call,{beforeAction:action=>['click','type','screenshot'].includes(action.type)});
assert.equal(result.type,'computer_call_output');assert.equal(result.call_id,call.call_id);assert.equal(effects.length,2);
assert.match(result.output.image_url,/^data:image\/png;base64,/);
await helper.execute({...call,actions:[{type:'double_click',x:0,y:0},{type:'click',button:'wheel',x:0,y:0}]});
assert.equal(effects.length,4);assert.equal(effects[2][1].click_count,2);assert.equal(effects[3][1].button,'middle');
const abort=new AbortController();abort.abort();
await assert.rejects(helper.execute(call,{signal:abort.signal}));assert.equal(effects.length,4);
console.log(JSON.stringify({passed:true,driver_contract:true,explicit_safety_decline:true,abort_before_effects:true}));
