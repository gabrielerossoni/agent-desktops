/** Window2-shaped API over one owned AgentDesktops job; never patches @oai/sky. */
function detail(result){
  if(result?.isError)throw new Error(result.structuredContent?.error||'AgentDesktops rejected the operation');
  if(!result?.structuredContent)throw new Error('Missing AgentDesktops structured response');
  return result.structuredContent;
}
function id(window){if(!Number.isSafeInteger(window?.id)||window.id<=0)throw new Error('Supply an owned Window returned by this client');return window.id;}
const buttons={left:'primary',l:'primary',right:'secondary',r:'secondary',middle:'middle',m:'middle'};

export function createWindowClient({job,client}={}){
  if(!job?.observe)throw new Error('Supply an authenticated AgentDesktops job');
  const states=new Map(),apps=new Map();
  const windowOf=raw=>({id:raw.hwnd,app:raw.app||apps.get(raw.pid)||'agent-desktops:'+job.activity,title:raw.title});
  async function act(operation,args){states.clear();return detail(await job[operation](args));}
  function reference(window,screenshotId,element=false){
    const state=states.get(id(window));if(!state)throw new Error('Observe this window with get_window_state before acting; prior state is stale');
    if(screenshotId!==undefined){
      const frame=state.screenshots.find(x=>x.id===screenshotId);
      if(!frame || (element&&frame.window!==window.id))throw new Error('Screenshot reference is stale or belongs to a different window');
      return {window:frame.window,observation_id:frame.id};
    }
    return {window:window.id,observation_id:state.observation_id};
  }
  return {
    target:'windows',
    async list_windows(){const result=detail(await job.observe({capture:false,include_related:false}));states.clear();return (result.windows||[]).map(windowOf);},
    async get_window(input){const found=(await this.list_windows()).find(w=>w.id===input?.id);if(!found)throw new Error('Window does not belong to this activity');return found;},
    async list_apps(){
      const windows=await this.list_windows();
      const installed=client?.call?detail(await client.call({operation:'list_apps'})).apps:[];
      const result=new Map(installed.map(app=>[app.id,{...app,windows:windows.filter(w=>w.app===app.id)}]));
      for(const window of windows){if(!result.has(window.app))result.set(window.app,{id:window.app,displayName:window.title,windows:[]});const app=result.get(window.app);if(!app.windows.some(w=>w.id===window.id))app.windows.push(window);app.isRunning=true;}
      return [...result.values()];
    },
    async launch_app({app}){
      if(typeof app!=='string'||!/[\\/]\S.*\.exe$/i.test(app))throw new Error('Only approved absolute executable app identifiers are supported; packaged activation is unavailable');
      const result=detail(await job.launch({executable:app,arguments:[]}));states.clear();for(const window of result.windows||[])apps.set(window.pid,app);
    },
    async get_window_state({window,include_screenshot=true,include_text=false}){
      const result=await job.observe({window:id(window),capture:include_screenshot,include_text,include_related:true}),data=detail(result);
      states.clear();
      const images=(result.content||[]).filter(b=>b.type==='image');
      if(images.length!==(data.screenshots||[]).length)throw new Error('Capture metadata does not match the image count');
      const raw=(data.windows||[]).find(w=>w.hwnd===window.id);
      if(!raw)throw new Error('Window disappeared while observing');
      const state={observation_id:data.observation_id,screenshots:data.screenshots||[]};states.set(window.id,state);
      return {window:windowOf(raw),accessibility:data.accessibility||null,
        screenshots:state.screenshots.map((frame,index)=>({...frame,url:`data:${images[index].mimeType};base64,${images[index].data}`})),
        ...(data.accessibility_error?{accessibility_error:data.accessibility_error}:{}),observation_id:data.observation_id};
    },
    async click(input){
      const button=buttons[input.mouse_button||'left'];if(!button)throw new Error('Unsupported mouse button');
      const ref=reference(input.window,input.screenshotId,input.element_index!==undefined);
      await act('click',{...ref,button,click_count:input.click_count??1,...(input.element_index!==undefined?{element_index:input.element_index}:{x:input.x,y:input.y})});
    },
    async press_key({window,key}){if(typeof key!=='string'||!key.trim())throw new Error('Supply a key chord');await act('key',{...reference(window),keys:key.split('+').map(k=>k.trim())});},
    async type_text({window,text}){await act('type',{...reference(window),text});},
    async scroll({window,screenshotId,x,y,scrollX=0,scrollY=0}){await act('scroll',{...reference(window,screenshotId),x,y,delta_x:scrollX,delta_y:-scrollY});},
    async drag({window,screenshotId,from_x,from_y,to_x,to_y}){await act('drag',{...reference(window,screenshotId),x:from_x,y:from_y,end_x:to_x,end_y:to_y});},
    async set_value({window,element_index,value}){await act('set_value',{...reference(window,undefined,true),element_index,value});},
    async perform_secondary_action({window,element_index,action}){await act('secondary_action',{...reference(window,undefined,true),element_index,action});},
    async activate_window(){throw new Error('Foreground activation is unavailable. The user visits this desktop through Win+Tab.');},
  };
}
