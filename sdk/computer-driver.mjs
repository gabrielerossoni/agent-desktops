/** Structural OpenAI ComputerDriver implementation. Safety approvals stay with ComputerToolset. */
const buttons={left:'primary',right:'secondary',wheel:'middle',middle:'middle'};
function detail(result){if(result?.isError)throw new Error(result.structuredContent?.error||'AgentDesktops rejected the operation');return result.structuredContent;}
function integer(value,name){if(!Number.isSafeInteger(value))throw new Error(name+' must be an integer');return value;}
function modifiers(action){if(action.keys==null)return [];if(!Array.isArray(action.keys)||action.keys.some(k=>typeof k!=='string'))throw new Error('Invalid held keys');return [...action.keys];}
function check(options){if(options?.signal?.aborted)throw options.signal.reason||new Error('Computer action aborted');}

export function createComputerDriver({job}={}){
  if(!job?.observe)throw new Error('Supply an authenticated AgentDesktops job');
  let frame=null,uncertain=false;
  async function observe(options){
    check(options);
    const result=await job.observe({include_related:false}),data=detail(result);
    check(options);
    const image=(result.content||[]).find(b=>b.type==='image');
    if(!data?.observation_id||!Number.isSafeInteger(data.window)||!image||image.mimeType!=='image/png')throw new Error('Owned window screenshot is unavailable');
    frame={window:data.window,observation_id:data.observation_id};return image;
  }
  async function act(operation,args,options){
    check(options);
    if(uncertain)throw new Error('Previous action delivery is uncertain; explicitly inspect with screenshot() before continuing');
    if(!frame)await observe(options);
    check(options);
    const target=frame;frame=null;
    try {detail(await job[operation]({...target,...args}));}catch(error){uncertain=true;throw error;}
  }
  return {
    async screenshot(options){const image=await observe(options);uncertain=false;return {type:'computer_screenshot',image_url:`data:image/png;base64,${image.data}`};},
    async click(action,options){const button=buttons[action.button||'left'];if(!button)throw new Error('Unsupported mouse button');await act('click',{x:integer(action.x,'x'),y:integer(action.y,'y'),button,modifiers:modifiers(action)},options);},
    async double_click(action,options){await act('click',{x:integer(action.x,'x'),y:integer(action.y,'y'),click_count:2,modifiers:modifiers(action)},options);},
    async move(action,options){await act('move',{x:integer(action.x,'x'),y:integer(action.y,'y'),modifiers:modifiers(action)},options);},
    async drag(action,options){
      if(!Array.isArray(action.path)||action.path.length<2||action.path.length>100)throw new Error('drag requires 2–100 path points');
      const path=action.path.map(p=>({x:integer(p.x,'path x'),y:integer(p.y,'path y')}));
      await act('drag',{path,modifiers:modifiers(action)},options);
    },
    async keypress(action,options){if(!Array.isArray(action.keys)||!action.keys.length||action.keys.some(k=>typeof k!=='string'))throw new Error('keypress requires keys');await act('key',{keys:[...action.keys]},options);},
    async scroll(action,options){await act('scroll',{x:integer(action.x,'x'),y:integer(action.y,'y'),delta_x:integer(action.scroll_x??0,'scroll_x'),delta_y:-integer(action.scroll_y??0,'scroll_y'),modifiers:modifiers(action)},options);},
    async type(action,options){if(typeof action.text!=='string')throw new Error('type requires text');await act('type',{text:action.text},options);},
    async wait(_action,options){check(options);frame=null;await new Promise(resolve=>setTimeout(resolve,500));check(options);},
  };
}
