"""Render the real GDI painter into owned memory; never capture/visit a desktop."""
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import struct
import sys
import zlib
from agentdesktops import native
from agentdesktops.banner import BannerPainter
from agentdesktops.glow import render_glow
from agentdesktops.indicator import BLEND

G,U=native.GDI,native.USER
native.signature(G,'SetViewportOrgEx',W.BOOL,W.HDC,C.c_int,C.c_int,C.POINTER(W.POINT))
native.signature(G,'SelectClipRgn',C.c_int,W.HDC,W.HANDLE)
alpha=C.WinDLL('msimg32',use_last_error=True)
native.signature(alpha,'AlphaBlend',W.BOOL,W.HDC,C.c_int,C.c_int,C.c_int,C.c_int,W.HDC,C.c_int,C.c_int,C.c_int,C.c_int,BLEND)


def png(width,height,bgra):
    rows=[]
    for y in range(height):
        row=bgra[y*width*4:(y+1)*width*4];rgb=bytearray(width*3)
        rgb[0::3]=row[2::4];rgb[1::3]=row[1::4];rgb[2::3]=row[0::4];rows.append(b'\0'+rgb)
    def chunk(name,body):return struct.pack('>I',len(body))+name+body+struct.pack('>I',zlib.crc32(name+body)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')


def render(width,height,scale,label,state,busy=False,flags=0):
    native.USER.SetThreadDpiAwarenessContext(C.c_void_p(-4))
    painter=BannerPainter();painter.set_scale(scale);screen=U.GetDC(None)
    memories=[];bitmaps=[];old_objects=[];buffers=[]
    def dib():
        dc=G.CreateCompatibleDC(screen);info=C.create_string_buffer(struct.pack('<IiiHHIIiiII',40,width,-height,1,32,0,width*height*4,0,0,0,0));bits=C.c_void_p()
        bitmap=G.CreateDIBSection(screen,info,0,C.byref(bits),None,0)
        if not dc or not bitmap:raise C.WinError(C.get_last_error())
        memories.append(dc);bitmaps.append(bitmap);old_objects.append(G.SelectObject(dc,bitmap));buffers.append(bits)
        return dc,bits
    brush=G.CreateSolidBrush(0x1C1C1C)
    try:
        dc,bits=dib();rect=W.RECT(0,0,width,height);U.FillRect(dc,C.byref(rect),brush)
        measured=painter.measure(dc,label)
        bw=min(round(560*scale),max(round(320*scale),measured+round(155*scale)),width-round(32*scale))
        bh=round(48*scale);bx=(width-bw)//2;by=round(40*scale);radius=round(8*scale)
        if state!='paused':
            glow,glow_bits=dib();data=render_glow(width,height,round(52*scale),(bx,by,bw,bh,radius),round(8*scale))
            C.memmove(glow_bits,(C.c_ubyte*len(data)).from_buffer(data),len(data))
            assert alpha.AlphaBlend(dc,0,0,width,height,glow,0,0,width,height,BLEND(0,0,255,1))
        region=G.CreateRoundRectRgn(bx,by,bx+bw+1,by+bh+1,radius*2,radius*2)
        G.SelectClipRgn(dc,region);G.SetViewportOrgEx(dc,bx,by,None)
        painter.paint(dc,bw,bh,label,state,busy,flags)
        G.SetViewportOrgEx(dc,0,0,None);G.SelectClipRgn(dc,None);G.DeleteObject(region)
        native.signature(G,'GdiFlush',W.BOOL)
        G.GdiFlush()
        raw=C.string_at(bits,width*height*4)
        banner=b''.join(raw[((by+y)*width+bx)*4:((by+y)*width+bx+bw)*4] for y in range(bh))
        return png(width,height,raw),png(bw,bh,banner),{'font':painter.face,'width':bw,'height':bh,'dpi':round(scale*96),'state':state,'busy':busy}
    finally:
        painter.close();G.DeleteObject(brush)
        for dc,bitmap,old in zip(memories,bitmaps,old_objects):G.SelectObject(dc,old);G.DeleteObject(bitmap);G.DeleteDC(dc)
        U.ReleaseDC(None,screen)


def main(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);records=[]
    variants=[('active',1920,1080,1.25,'Controllo fatture','running',False,0),
              ('paused',1920,1080,1.25,'Controllo fatture','paused',False,0),
              ('busy',1280,720,1,'Verifica del sito','running',True,0),
              ('long-200',1600,900,2,'Verifica e aggiornamento delle informazioni del progetto scolastico','running',False,0x10)]
    for name,w,h,scale,label,state,busy,flags in variants:
        full,bar,record=render(w,h,scale,label,state,busy,flags)
        (folder/(name+'.png')).write_bytes(full);(folder/(name+'-banner.png')).write_bytes(bar)
        assert record['font'].startswith('Segoe UI'),record
        records.append({'name':name,**record})
    (folder/'render.json').write_text(json.dumps(records,indent=2));print(json.dumps(records))


if __name__=='__main__':main(sys.argv[1])
