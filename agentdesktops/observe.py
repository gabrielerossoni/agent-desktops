"""Read-only observations of owned windows, independent of input-worker attachment."""
import base64
import struct
from . import native,accessibility
from .capture import scoped_capture


def related_targets(windows,selected):
    owners={w['hwnd']:w.get('owner',0) for w in windows}
    def root(hwnd):
        seen=set()
        for _ in range(8):
            if hwnd in seen or owners.get(hwnd) not in owners:return hwnd
            seen.add(hwnd);hwnd=owners[hwnd]
        return hwnd
    family=root(selected)
    return [selected,*[w['hwnd'] for w in windows if w['hwnd']!=selected and root(w['hwnd'])==family]]


def observe(broker,job,arguments):
    if job.restored:broker.recover(job)
    found=broker.refresh(job)
    response={'job':job.metadata(),'windows':found,'coordinates':'physical client screenshot pixels',
              'screenshots':[],'accessibility':None}
    if not found:return response
    hwnd=int(arguments['window']) if arguments.get('window') is not None else job.selected
    job.require_target(broker.desktops,hwnd)
    job.selected=hwnd
    job.observations.invalidate()
    # Other owned top-level windows are separate surfaces, never a global desktop capture.
    targets=[hwnd]
    if arguments.get('include_related',True):
        targets=related_targets(found,hwnd)
    z_order={w['hwnd']:len(found)-i for i,w in enumerate(found)}
    images=[]
    for z_index,target in enumerate(targets[:4]):
        pid=job.require_target(broker.desktops,target)
        if hasattr(broker,'policy'):broker.policy.authorize_target(pid,job.processes[pid])
        bounds=native.client_bounds(target)
        generation=native.window_generation(target,create=True)
        png=None
        backend=None
        snapshot={}
        if target==hwnd and arguments.get('include_text',False):
            try:snapshot=accessibility.request({'operation':'snapshot','hwnd':target,'pid':pid,'creation':job.processes[pid],'generation':generation})
            except RuntimeError as error:response['accessibility_error']=str(error)
        if arguments.get('capture',True):
            capture=scoped_capture(job,broker.desktops,target,backend=arguments.get('capture_backend','auto'),generation=generation)
            backend=capture.get('backend','readonly-printwindow')
            blocks=[b for b in capture.get('content',[]) if b.get('type')=='image']
            if len(blocks)!=1 or blocks[0].get('mimeType')!='image/png':raise RuntimeError('Capture did not return one PNG frame')
            png=base64.b64decode(blocks[0]['data'],validate=True)
            if png[:8]!=b'\x89PNG\r\n\x1a\n' or len(png)<33:raise RuntimeError('Invalid PNG capture')
            width,height=struct.unpack('>II',png[16:24])
            if (width,height)!=(bounds['width'],bounds['height']):raise RuntimeError('Capture geometry changed; observe again')
            images.append(blocks[0])
        job.require_target(broker.desktops,target)
        if bounds!=native.client_bounds(target):raise RuntimeError('Window geometry changed during observation; observe again')
        if native.window_generation(target)!=generation:raise RuntimeError('Window generation changed during observation; observe again')
        frame=job.observations.record(target,pid,job.processes[pid],bounds,png=png,
            elements=snapshot.get('nodes',[]),backend=backend,generation=generation,dpi=next((w.get('dpi',96) for w in found if w['hwnd']==target),96))
        if png is not None:frame.setdefault('quality',{}).update(capture.get('quality',{}))
        if target==hwnd:
            response['observation_id']=frame['id']
            response['window']=hwnd
            if arguments.get('include_text',False):response['accessibility']=accessibility.describe(snapshot)
        if png is not None:response['screenshots'].append(job.observations.metadata(frame,z_order.get(target,z_index)))
    if images:response['capture']={'content':images}
    return response
