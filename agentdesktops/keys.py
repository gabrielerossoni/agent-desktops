"""Canonical aliases for the public window API; no OS keyboard injection."""
import re
ALIASES={'control_l':'ctrl','control_r':'ctrl','control':'ctrl','ctrl':'ctrl','shift_l':'shift','shift_r':'shift',
    'alt_l':'alt','alt_r':'alt','meta_l':'leftwin','meta_r':'rightwin','super_l':'leftwin','super_r':'rightwin','win':'leftwin',
    'return':'enter','escape':'esc','backspace':'backspace','back_space':'backspace','prior':'pageup','next':'pagedown',
    'page_up':'pageup','page_down':'pagedown','space':'space','delete':'delete','insert':'insert',
    'period':'.','comma':',','slash':'/','backslash':'\\','semicolon':';','apostrophe':"'",'minus':'minus','-':'minus','equal':'=',
    'bracketleft':'[','bracketright':']','grave':'`'}
NAMED=set('backspace tab enter shift ctrl alt pause capslock esc space pageup pagedown end home left up right down printscreen insert delete leftwin rightwin menu multiply add subtract decimal divide numlock scrolllock leftshift rightshift leftctrl rightctrl leftalt rightalt semicolon equals comma minus period slash backtick leftbracket backslash rightbracket quote'.split())
SHIFTED={'greater':'.','less':',','colon':';','underscore':'minus','plus':'='}


def normalize(keys):
    if not isinstance(keys,list) or not 1<=len(keys)<=8 or not all(isinstance(k,str) and k.strip() for k in keys):raise ValueError('keys must contain 1–8 key names')
    result=[]
    for key in keys:
        key=key.strip().lower();key=ALIASES.get(key,key)
        if key in SHIFTED:
            if 'shift' not in result:result.append('shift')
            key=SHIFTED[key]
        if key.startswith(('kp_','numpad_')):
            digit=key.split('_',1)[1]
            if len(digit)==1 and digit.isdigit():key='numpad'+digit
            elif digit=='enter':key='enter'
        valid=(key in NAMED or (len(key)==1 and key in ';=,./`[\\]\'') or re.fullmatch(r'[a-z0-9]|f(?:[1-9]|1\d|2[0-4])|numpad\d',key))
        if not valid:raise ValueError('Unsupported virtual key name')
        if key in result:raise ValueError('Duplicate modifiers or keys are not supported')
        result.append(key)
    if len(result)>8:raise ValueError('Expanded chord exceeds 8 keys')
    return result
