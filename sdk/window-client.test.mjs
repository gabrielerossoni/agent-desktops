import test from 'node:test';
import assert from 'node:assert/strict';
import { createWindowClient } from './window-client.mjs';
import { createComputerDriver } from './computer-driver.mjs';

const png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aCFsAAAAASUVORK5CYII=';
function fixture(){
  const calls=[];let serial=0;
  const job={activity:'work',async observe(args){calls.push(['observe',args]);const id='frame-'+(++serial);return {structuredContent:{window:123,observation_id:id,windows:[{hwnd:123,pid:10,title:'Fixture'}],accessibility:{tree:'[0] Edit Title'},screenshots:args?.capture===false?[]:[{id,window:123,width:1,height:1,originX:20,originY:30,zIndex:0}]},content:args?.capture===false?[]:[{type:'image',mimeType:'image/png',data:png}]};}};
  for(const name of ['launch','click','move','type','key','scroll','drag','set_value','secondary_action'])job[name]=async args=>{calls.push([name,args]);return {structuredContent:{window:123}};};
  return {job,calls};
}
test('window API uses observed ids, supports elements and refuses stale frames',async()=>{
  const {job,calls}=fixture(),sky=createWindowClient({job});const window={id:123,app:'fixture'};
  const state=await sky.get_window_state({window,include_text:true});
  assert.equal(state.screenshots[0].originX,20);assert.equal(state.accessibility.tree,'[0] Edit Title');
  await sky.set_value({window,element_index:0,value:'new'});
  assert.equal(calls.at(-1)[0],'set_value');assert.equal(calls.at(-1)[1].observation_id,'frame-1');
  await assert.rejects(sky.click({window,x:0,y:0,screenshotId:state.screenshots[0].id}),/observe|state|stale/i);
});
test('global activation is explicitly unsupported',async()=>{
  const {job,calls}=fixture(),sky=createWindowClient({job});
  await assert.rejects(sky.activate_window({window:{id:123,app:'fixture'}}),/foreground|activate/i);
  assert.equal(calls.length,0);
});
test('computer driver returns native screenshot and preserves drag path and modifiers',async()=>{
  const {job,calls}=fixture(),driver=createComputerDriver({job});
  const image=await driver.screenshot();assert.equal(image.type,'computer_screenshot');assert.match(image.image_url,/^data:image\/png;base64,/);
  await driver.drag({type:'drag',path:[{x:0,y:0},{x:0,y:0}],keys:['CTRL']});
  assert.deepEqual(calls.at(-1),['drag',{window:123,observation_id:'frame-1',path:[{x:0,y:0},{x:0,y:0}],modifiers:['CTRL']}]);
});
test('driver reports unsupported key and pointer actions instead of silently ignoring them',async()=>{
  const {job}=fixture(),driver=createComputerDriver({job});
  await assert.rejects(driver.click({type:'click',button:'unsupported',x:0,y:0}),/button/i);
  await assert.rejects(driver.keypress({type:'keypress',keys:[]}),/keys/i);
});
test('cancellation during an internal observation prevents a later click',async()=>{
  const {job,calls}=fixture(),abort=new AbortController(),observe=job.observe;
  job.observe=async args=>{const result=await observe(args);abort.abort(new Error('cancelled'));return result;};
  const driver=createComputerDriver({job});
  await assert.rejects(driver.click({type:'click',button:'left',x:0,y:0},{signal:abort.signal}),/cancelled|aborted/i);
  assert.equal(calls.filter(([name])=>name==='click').length,0);
});
