"""Validate complete virtual gestures before sending any edge to the scoped engine."""
from contextlib import contextmanager
import time
from .keys import normalize


def point(value,bounds):
    if not isinstance(value,dict):raise ValueError('A point needs x and y')
    x,y=value.get('x'),value.get('y')
    if type(x) is not int or type(y) is not int or not 0<=x<bounds['width'] or not 0<=y<bounds['height']:
        raise ValueError('Coordinates must be integer pixels inside the selected client screenshot')
    return x,y


@contextmanager
def held_keys(send,keys):
    held=[];failure=None
    try:
        for key in keys:
            held.append(key)
            send('key',key=key,pressed=True)
        yield
    except BaseException as error:
        failure=error;raise
    finally:
        errors=[]
        for key in reversed(held):
            try:send('key',key=key,pressed=False)
            except Exception as error:errors.append(error)
        if errors and failure is None:raise RuntimeError('Virtual key release is uncertain; inspect this paused job') from errors[0]


def perform(operation,args,bounds,send):
    raw_modifiers=args.get('modifiers',[])
    if not isinstance(raw_modifiers,list):raise ValueError('modifiers must be a list')
    modifiers=normalize(raw_modifiers) if raw_modifiers else []
    if any(key not in ('ctrl','shift','alt','leftwin','rightwin') for key in modifiers):raise ValueError('Only modifiers may be held across a pointer gesture')
    points=[];wheels=[];keys=[];text=None
    button=args.get('button','primary');count=args.get('click_count',1)
    if operation in ('click','move'):
        if button not in ('primary','secondary','middle'):raise ValueError('Unknown mouse button')
        if type(count) is not int or not 1<=count<=3:raise ValueError('click_count must be 1, 2 or 3')
        points=[point(args,bounds)]
    elif operation=='drag':
        if 'path' in args:
            if not isinstance(args['path'],list) or not 2<=len(args['path'])<=100:raise ValueError('drag path must have 2–100 points')
            points=[point(p,bounds) for p in args['path']]
        else:
            start=point(args,bounds);end=point({'x':args.get('end_x'),'y':args.get('end_y')},bounds)
            points=[(round(start[0]+(end[0]-start[0])*step/20),round(start[1]+(end[1]-start[1])*step/20)) for step in range(21)]
    elif operation=='scroll':
        if 'x' in args or 'y' in args:points=[point(args,bounds)]
        if 'delta_x' in args or 'delta_y' in args:wheels=[('horizontal',args.get('delta_x',0)),('vertical',args.get('delta_y',0))]
        else:wheels=[(args.get('axis','vertical'),args.get('delta'))]
        if any(axis not in ('horizontal','vertical') or type(delta) is not int or not -32768<=delta<=32767 for axis,delta in wheels):
            raise ValueError('Wheel deltas must be signed 16-bit integers with a valid axis')
    elif operation=='key':keys=normalize(args.get('keys'))
    elif operation=='type':
        text=args.get('text')
        if not isinstance(text,str) or len(text)>16384:raise ValueError('text must be a string of at most 16384 characters')
    else:raise ValueError('Unknown virtual gesture')

    def move(coordinates):send('move_to',x=bounds['x']+coordinates[0],y=bounds['y']+coordinates[1])
    with held_keys(send,modifiers):
        if points:move(points[0])
        if operation=='click':
            for index in range(count):
                try:
                    send('button',button=button,pressed=True);time.sleep(.02)
                finally:send('button',button=button,pressed=False)
                if index+1<count:time.sleep(.04)
        elif operation=='drag':
            try:
                send('button',button='primary',pressed=True)
                for coordinates in points[1:]:move(coordinates);time.sleep(.015)
            finally:send('button',button='primary',pressed=False)
        elif operation=='scroll':
            for axis,delta in wheels:
                if delta:send('wheel',delta=delta,axis=axis)
        elif operation=='key':
            with held_keys(send,keys):pass
        elif operation=='type':send('text',text=text)
