"""Short-lived observation references; never persist UI contents or element handles."""
import copy
import hashlib
import time
import uuid


def public_elements(elements):
    result=[]
    for index,node in enumerate(elements):
        item={key:copy.deepcopy(value) for key,value in node.items() if key not in ('path','runtime_id','fingerprint','anchor')}
        item['index']=index
        if item.get('is_password'):
            item['name']='[password]';item['value']=None;item.pop('text',None)
        result.append(item)
    return result


class Observations:
    def __init__(self,ttl=60,clock=time.monotonic):
        self.ttl,self.clock=ttl,clock
        self.frames={}
        self.history={}

    def invalidate(self):
        self.frames.clear()

    def record(self,hwnd,pid,token,bounds,png=None,elements=(),**extra):
        now=self.clock()
        for key,item in list(self.frames.items()):
            if item['window']==hwnd or now-item['_time']>self.ttl:self.frames.pop(key,None)
        if len(self.frames)>=8:self.frames.pop(next(iter(self.frames)))
        item={'id':uuid.uuid4().hex,'window':hwnd,'pid':pid,'creation':token,'bounds':dict(bounds),
              'elements':copy.deepcopy(list(elements)[:256]),'_time':now,**extra}
        if png is not None:
            digest=hashlib.sha256(png).hexdigest()
            old=self.history.get(hwnd)
            since=old[1] if old and old[0]==digest else now
            self.history[hwnd]=(digest,since)
            if len(self.history)>16:self.history.pop(next(iter(self.history)))
            item['quality']={'sha256':digest,'unchanged_for_seconds':round(now-since,2),
                             'note':'Unchanged pixels can be normal; this alone does not establish a frozen app.'}
        self.frames[item['id']]=item
        return item

    def require(self,identity,hwnd,pid,token,bounds,generation=None):
        item=self.frames.get(identity) if isinstance(identity,str) else None
        if item is None:raise RuntimeError('Unknown or invalidated observation; observe this window again')
        if self.clock()-item['_time']>self.ttl:raise RuntimeError('The observation expired; observe this window again')
        if (item['window'],item['pid'],item['creation'],item['bounds'])!=(hwnd,pid,token,bounds):
            raise RuntimeError('Window, process identity or geometry changed since the observation')
        if item.get('generation')!=generation:raise RuntimeError('Window generation changed since the observation')
        return item

    @staticmethod
    def element(frame,index):
        if type(index) is not int or not 0<=index<len(frame['elements']):
            raise ValueError('element_index must be an index in the current accessibility observation')
        return frame['elements'][index]

    @staticmethod
    def metadata(frame,z_index=0):
        bounds=frame['bounds']
        return {'id':frame['id'],'window':frame['window'],'width':bounds['width'],'height':bounds['height'],
                'originX':bounds['x'],'originY':bounds['y'],'zIndex':z_index,
                **{key:frame[key] for key in ('quality','dpi','backend') if key in frame}}
