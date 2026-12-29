//! Bounded, process-scoped UIA3 worker. It never requests focus or uses global input.
use anyhow::{Result, bail, ensure};
use serde::Deserialize;
use serde_json::{Value,json};
use std::{collections::{VecDeque,HashSet},io::{self,Read,Write}};
mod wgc;
use windows::{core::{Interface,BSTR},Win32::{
    Foundation::{HWND,FILETIME,CloseHandle},
    System::{Com::{CoCreateInstance,CoInitializeEx,CoUninitialize,CLSCTX_INPROC_SERVER,COINIT_MULTITHREADED},
        Threading::{OpenProcess,GetProcessTimes,PROCESS_QUERY_LIMITED_INFORMATION},
        Ole::{SafeArrayDestroy,SafeArrayGetElement,SafeArrayGetLBound,SafeArrayGetUBound}},
    UI::{Accessibility::*,HiDpi::{SetThreadDpiAwarenessContext,DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2},
        WindowsAndMessaging::{GetWindowThreadProcessId,IsChild,EnumChildWindows}}}};

#[derive(Deserialize)]
struct Request {hwnd:usize,pid:u32,creation:String,operation:String,element:Option<Value>,value:Option<String>,generation:Option<usize>}
fn short(value:String)->String {value.chars().take(2048).collect()}
unsafe fn scope(request:&Request)->Result<()> {
    let mut pid=0;
    unsafe {GetWindowThreadProcessId(HWND(request.hwnd as _),Some(&mut pid));}
    ensure!(pid==request.pid && pid!=0,"UIA root window ownership changed");
    if let Some(expected)=request.generation {
        let actual=unsafe {windows::Win32::UI::WindowsAndMessaging::GetPropW(HWND(request.hwnd as _),windows::core::w!("AgentDesktops.Observation.Generation"))};
        ensure!(expected!=0 && actual.0 as usize==expected,"Window generation changed inside the native worker");
    }
    let handle=unsafe {OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,false,pid)}?;
    let mut creation=FILETIME::default();let mut exit=FILETIME::default();let mut kernel=FILETIME::default();let mut user=FILETIME::default();
    let result=unsafe {GetProcessTimes(handle,&mut creation,&mut exit,&mut kernel,&mut user)};
    unsafe {let _=CloseHandle(handle);}
    result?;
    let token=((creation.dwHighDateTime as u64)<<32)|creation.dwLowDateTime as u64;
    ensure!(token.to_string()==request.creation,"UIA process creation identity changed");
    Ok(())
}
unsafe fn runtime_id(element:&IUIAutomationElement)->Result<Vec<i32>> {
    let array=unsafe {element.GetRuntimeId()}?;
    let result=(||->Result<Vec<i32>> {
        let lo=unsafe {SafeArrayGetLBound(array,1)}?;let hi=unsafe {SafeArrayGetUBound(array,1)}?;
        ensure!(hi>=lo && hi-lo<128,"Invalid accessibility runtime ID");
        let mut result=Vec::new();
        for index in lo..=hi {let mut value=0i32;unsafe {SafeArrayGetElement(array,&index,&mut value as *mut _ as _)}?;result.push(value);}
        Ok(result)
    })();
    unsafe {let _=SafeArrayDestroy(array);}
    result
}
fn role(id:i32)->&'static str {match id {
    50000=>"Button",50001=>"Calendar",50002=>"CheckBox",50003=>"ComboBox",50004=>"Edit",50005=>"Hyperlink",
    50006=>"Image",50007=>"ListItem",50008=>"List",50009=>"Menu",50010=>"MenuBar",50011=>"MenuItem",
    50012=>"ProgressBar",50013=>"RadioButton",50014=>"ScrollBar",50015=>"Slider",50016=>"Spinner",50018=>"Tab",
    50019=>"TabItem",50020=>"Text",50023=>"Tree",50024=>"TreeItem",50026=>"Group",50029=>"DataItem",50030=>"Document",
    50032=>"Window",50033=>"Pane",_=>"Control"}}
unsafe fn node(element:&IUIAutomationElement,path:&[usize],depth:usize,anchor:usize)->Result<Value> {
    let password=unsafe {element.CurrentIsPassword()}?.as_bool();
    let rect=unsafe {element.CurrentBoundingRectangle()}?;
    let mut result=json!({"name":if password {"[password]".into()} else {short(unsafe {element.CurrentName()}?.to_string())},
        "role":role(unsafe {element.CurrentControlType()}?.0),"automation_id":short(unsafe {element.CurrentAutomationId()}?.to_string()),
        "class_name":short(unsafe {element.CurrentClassName()}?.to_string()),"depth":depth,"path":path,"anchor":anchor,
        "runtime_id":unsafe {runtime_id(element)}?,"enabled":unsafe {element.CurrentIsEnabled()}?.as_bool(),
        "offscreen":unsafe {element.CurrentIsOffscreen()}?.as_bool(),"focused":unsafe {element.CurrentHasKeyboardFocus()}?.as_bool(),
        "is_password":password,"bounds":{"x":rect.left,"y":rect.top,"width":rect.right-rect.left,"height":rect.bottom-rect.top},
        "value":null,"actions":[]});
    if !password {
        let mut actions=vec![];
        if let Ok(value)=unsafe {element.GetCurrentPatternAs::<IUIAutomationValuePattern>(UIA_ValuePatternId)} {
            result["value"]=json!(short(unsafe {value.CurrentValue()}?.to_string()));
            // Some Win32 title bars advertise a writable value but ignore SetValue.
            if unsafe {element.CurrentControlType()}? != UIA_TitleBarControlTypeId
                && !unsafe {value.CurrentIsReadOnly()}?.as_bool(){actions.push("Set Value");}
        }
        for (id,label) in [(UIA_InvokePatternId,"Invoke"),(UIA_TogglePatternId,"Toggle"),(UIA_SelectionItemPatternId,"Select"),
                (UIA_ExpandCollapsePatternId,"Expand"),(UIA_ExpandCollapsePatternId,"Collapse"),(UIA_ScrollItemPatternId,"Scroll Into View")] {
            if unsafe {element.GetCurrentPattern(id)}.is_ok(){actions.push(label);}
        }
        if unsafe {element.GetCurrentPattern(UIA_ScrollPatternId)}.is_ok(){actions.extend(["Scroll Up","Scroll Down","Scroll Left","Scroll Right"]);}
        result["actions"]=json!(actions);
    }
    Ok(result)
}
unsafe extern "system" fn child_callback(hwnd:HWND,lparam:windows::Win32::Foundation::LPARAM)->windows::core::BOOL {
    let children=unsafe {&mut *(lparam.0 as *mut Vec<usize>)};
    children.push(hwnd.0 as usize);(children.len()<128).into()
}
unsafe fn execute(request:&Request)->Result<Value> {
    unsafe {scope(request)}?;
    let automation:IUIAutomation=unsafe {CoCreateInstance(&CUIAutomation,None,CLSCTX_INPROC_SERVER)}?;
    if let Ok(version)=automation.cast::<IUIAutomation2>() {unsafe {version.SetConnectionTimeout(1500)?;version.SetTransactionTimeout(2000)?;}}
    let root=unsafe {automation.ElementFromHandle(HWND(request.hwnd as _))}?;
    ensure!(unsafe {root.CurrentProcessId()}? as u32==request.pid,"UIA root provider is outside the owned process");
    let walker=unsafe {automation.ControlViewWalker()}?;
    if request.operation=="snapshot" {
        let mut queue=VecDeque::from([(root,Vec::<usize>::new(),0usize,0usize)]);
        let mut nodes=vec![];let mut truncated=false;let mut seen=HashSet::new();
        let mut document=String::new();let mut selected=String::new();
        while let Some((element,path,depth,anchor))=queue.pop_front() {
            if nodes.len()>=256{truncated=true;break;}
            if unsafe {element.CurrentProcessId()}? as u32!=request.pid{continue;}
            let value=unsafe {node(&element,&path,depth,anchor)}?;
            if !seen.insert(value["runtime_id"].to_string()){continue;}
            if document.is_empty() && value["is_password"]==false {
                if let Ok(pattern)=unsafe {element.GetCurrentPatternAs::<IUIAutomationTextPattern>(UIA_TextPatternId)} {
                    if let Ok(range)=unsafe {pattern.DocumentRange()} {if let Ok(text)=unsafe {range.GetText(16384)} {document=text.to_string();}}
                    if let Ok(ranges)=unsafe {pattern.GetSelection()} {if unsafe {ranges.Length()}.unwrap_or(0)>0 {
                        if let Ok(range)=unsafe {ranges.GetElement(0)} {if let Ok(text)=unsafe {range.GetText(16384)} {selected=text.to_string();}}
                    }}
                }
            }
            nodes.push(value);
            if depth>=24{truncated=true;continue;}
            let mut child=unsafe {walker.GetFirstChildElement(&element)}.ok();
            if depth==0 {
                let mut handles=Vec::<usize>::new();
                unsafe {let _=EnumChildWindows(Some(HWND(request.hwnd as _)),Some(child_callback),windows::Win32::Foundation::LPARAM(&mut handles as *mut _ as isize));}
                for hwnd in handles {
                    if unsafe {IsChild(HWND(request.hwnd as _),HWND(hwnd as _))}.as_bool() {
                        if let Ok(child)=unsafe {automation.ElementFromHandle(HWND(hwnd as _))}{queue.push_back((child,vec![],1,hwnd));}
                    }
                }
            }
            let mut index=0;
            while let Some(current)=child {
                if index>=256 || nodes.len()+queue.len()>=256{truncated=true;break;}
                child=unsafe {walker.GetNextSiblingElement(&current)}.ok();
                let mut next=path.clone();next.push(index);queue.push_back((current,next,depth+1,anchor));index+=1;
            }
        }
        if nodes.iter().any(|n|n["is_password"]==true){document.clear();selected.clear();}
        unsafe {scope(request)}?;
        return Ok(json!({"nodes":nodes,"truncated":truncated,"document_text":document,"selected_text":selected,"provider":"native-uia3"}));
    }
    let expected=request.element.as_ref().ok_or_else(||anyhow::anyhow!("Missing observed accessibility element"))?;
    let mut element=root;
    if let Some(anchor)=expected["anchor"].as_u64().filter(|v|*v!=0) {
        ensure!(unsafe {IsChild(HWND(request.hwnd as _),HWND(anchor as usize as _))}.as_bool(),"UIA child left the owned root");
        element=unsafe {automation.ElementFromHandle(HWND(anchor as usize as _))}?;
    }
    let path=expected["path"].as_array().ok_or_else(||anyhow::anyhow!("Invalid UIA path"))?;
    ensure!(path.len()<=24,"Invalid UIA path");
    for position in path {
        let index=position.as_u64().filter(|v|*v<256).ok_or_else(||anyhow::anyhow!("Invalid UIA path index"))?;
        element=unsafe {walker.GetFirstChildElement(&element)}?;
        for _ in 0..index{element=unsafe {walker.GetNextSiblingElement(&element)}?;}
    }
    ensure!(unsafe {element.CurrentProcessId()}? as u32==request.pid,"UIA target left the owned process");
    let actual=unsafe {node(&element,&[],0,0)}?;
    for key in ["runtime_id","name","role","automation_id"]{ensure!(actual[key]==expected[key],"Accessibility element identity changed; observe again");}
    ensure!(actual["is_password"]==false && actual["enabled"]==true,"UIA target is protected or disabled");
    unsafe {scope(request)}?;
    unsafe {
        match request.operation.as_str() {
            "set_value"=>{let text=request.value.as_deref().ok_or_else(||anyhow::anyhow!("Missing value"))?;ensure!(text.chars().count()<=16384,"Value too long");
                ensure!(element.CurrentControlType()? != UIA_TitleBarControlTypeId,"Title bars are not editable fields");
                let pattern=element.GetCurrentPatternAs::<IUIAutomationValuePattern>(UIA_ValuePatternId)?;ensure!(!pattern.CurrentIsReadOnly()?.as_bool(),"Value is read-only");pattern.SetValue(&BSTR::from(text))?;},
            "invoke"=>element.GetCurrentPatternAs::<IUIAutomationInvokePattern>(UIA_InvokePatternId)?.Invoke()?,
            "toggle"=>element.GetCurrentPatternAs::<IUIAutomationTogglePattern>(UIA_TogglePatternId)?.Toggle()?,
            "select"=>element.GetCurrentPatternAs::<IUIAutomationSelectionItemPattern>(UIA_SelectionItemPatternId)?.Select()?,
            "expand"=>element.GetCurrentPatternAs::<IUIAutomationExpandCollapsePattern>(UIA_ExpandCollapsePatternId)?.Expand()?,
            "collapse"=>element.GetCurrentPatternAs::<IUIAutomationExpandCollapsePattern>(UIA_ExpandCollapsePatternId)?.Collapse()?,
            "scroll into view"=>element.GetCurrentPatternAs::<IUIAutomationScrollItemPattern>(UIA_ScrollItemPatternId)?.ScrollIntoView()?,
            direction @ ("scroll up"|"scroll down"|"scroll left"|"scroll right")=>{
                let (h,v)=match direction {"scroll up"=>(ScrollAmount_NoAmount,ScrollAmount_SmallDecrement),"scroll down"=>(ScrollAmount_NoAmount,ScrollAmount_SmallIncrement),"scroll left"=>(ScrollAmount_SmallDecrement,ScrollAmount_NoAmount),_=>(ScrollAmount_SmallIncrement,ScrollAmount_NoAmount)};
                element.GetCurrentPatternAs::<IUIAutomationScrollPattern>(UIA_ScrollPatternId)?.Scroll(h,v)?;},
            _=>bail!("Unsupported accessibility action; foreground actions are unavailable")
        }
    }
    let closed=!unsafe {windows::Win32::UI::WindowsAndMessaging::IsWindow(Some(HWND(request.hwnd as _)))}.as_bool();
    if !closed {unsafe {scope(request)}?;}
    Ok(json!({"ok":true,"target_closed":closed,"delivery":"owned-uia3","verify":"Observe to confirm the application result"}))
}
fn main() {
    enum Output {Json(Value),Png(Vec<u8>)}
    let result=(||->Result<Output>{
        let mut input=String::new();io::stdin().take(200_001).read_to_string(&mut input)?;ensure!(input.len()<=200_000,"UIA request too large");
        let request:Request=serde_json::from_str(&input)?;
        unsafe {SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);CoInitializeEx(None,COINIT_MULTITHREADED).ok()?;}
        let result=match request.operation.as_str() {"capture"=>unsafe {wgc::capture(&request)}.map(Output::Png),
            "capture_printwindow"=>unsafe {wgc::printwindow(&request)}.map(Output::Png),_=>unsafe {execute(&request)}.map(Output::Json)};
        unsafe {CoUninitialize();} result
    })();
    match result {Ok(Output::Json(value))=>println!("{value}"),Ok(Output::Png(bytes))=>{let _=io::stdout().write_all(&bytes);},Err(error)=>{println!("{}",json!({"error":error.to_string().chars().take(400).collect::<String>()}));std::process::exit(1);}}
}
