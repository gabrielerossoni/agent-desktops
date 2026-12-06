"""Native banner painting shared by the live indicator and offscreen previews."""
import ctypes as C
from ctypes import wintypes as W
from .native import GDI,USER,signature

signature(GDI,'CreateFontW',W.HFONT,*([C.c_int]*5),*([W.DWORD]*8),W.LPCWSTR)
signature(GDI,'CreateSolidBrush',W.HBRUSH,W.DWORD)
signature(GDI,'SelectObject',W.HANDLE,W.HDC,W.HANDLE)
signature(GDI,'DeleteObject',W.BOOL,W.HANDLE)
signature(GDI,'SetTextColor',W.DWORD,W.HDC,W.DWORD)
signature(GDI,'SetBkMode',C.c_int,W.HDC,C.c_int)
signature(GDI,'GetTextFaceW',C.c_int,W.HDC,C.c_int,W.LPWSTR)
signature(GDI,'Polygon',W.BOOL,W.HDC,C.POINTER(W.POINT),C.c_int)
signature(USER,'FillRect',C.c_int,W.HDC,C.POINTER(W.RECT),W.HBRUSH)
signature(USER,'DrawTextW',C.c_int,W.HDC,W.LPCWSTR,C.c_int,C.POINTER(W.RECT),W.UINT)
signature(USER,'DrawFocusRect',W.BOOL,W.HDC,C.POINTER(W.RECT))


class BannerPainter:
    def __init__(self):
        self.scale=None;self.fonts=[];self.face=None
        self.brushes=[GDI.CreateSolidBrush(color) for color in
                      (0xAD6E00,0xB97B08,0x965E00,0x563A17,0x694A20,0xFFFFFF,0xCD9C65)]
        if not all(self.brushes):self.close();raise C.WinError(C.get_last_error())

    def set_scale(self,scale):
        if scale==self.scale:return
        fonts=[GDI.CreateFontW(-round(size*scale),0,0,0,weight,0,0,0,1,0,0,5,0,face)
               for size,weight,face in ((13,600,'Segoe UI Semibold'),(11,400,'Segoe UI'))]
        if not all(fonts):
            for font in fonts:
                if font:GDI.DeleteObject(font)
            raise C.WinError(C.get_last_error())
        for font in self.fonts:GDI.DeleteObject(font)
        self.fonts,self.scale=fonts,scale

    def measure(self,dc,label):
        old=GDI.SelectObject(dc,self.fonts[0]);rect=W.RECT();face=C.create_unicode_buffer(64)
        try:
            GDI.GetTextFaceW(dc,len(face),face);self.face=face.value
            USER.DrawTextW(dc,label,len(label),C.byref(rect),0xC20)
            return rect.right
        finally:GDI.SelectObject(dc,old)

    def paint(self,dc,width,height,label,state,busy=False,flags=0):
        scale=self.scale;px=lambda value:round(value*scale)
        paused=state=='paused';pressed=bool(flags&1);hot=bool(flags&0x40)
        background=3+int(hot) if paused else 2 if pressed else 1 if hot else 0
        rect=W.RECT(0,0,width,height);USER.FillRect(dc,C.byref(rect),self.brushes[background])
        GDI.SetBkMode(dc,1)
        action_width=min(px(112),max(px(80),width//3))
        divider=width-action_width
        line=W.RECT(divider,px(12),divider+max(1,px(1)),height-px(12))
        USER.FillRect(dc,C.byref(line),self.brushes[6])
        previous=GDI.SelectObject(dc,self.fonts[0])
        try:
            title=W.RECT(px(16),px(6),divider-px(14),px(27))
            GDI.SetTextColor(dc,0xFFFFFF)
            USER.DrawTextW(dc,label,-1,C.byref(title),0x8824)
            GDI.SelectObject(dc,self.fonts[1]);GDI.SetTextColor(dc,0xFFFFFF if hot else 0xFFEFDC)
            detail='Operazione in corso…' if busy else 'In pausa' if paused else 'Codex al lavoro · Esc per pausa'
            status=W.RECT(px(16),px(26),divider-px(14),height-px(5))
            USER.DrawTextW(dc,detail,-1,C.byref(status),0x8824)
            GDI.SelectObject(dc,self.fonts[0]);GDI.SetTextColor(dc,0xFFFFFF)
            action='Attendi' if busy else 'Riprendi' if paused else 'Pausa'
            action_rect=W.RECT(divider+px(27),0,width-px(10),height)
            USER.DrawTextW(dc,action,-1,C.byref(action_rect),0x8825)
            icon_x=divider+px(12);icon_y=(height-px(12))//2
            if paused:
                old_brush=GDI.SelectObject(dc,self.brushes[5])
                # NULL_PEN avoids an unrelated default black outline.
                signature(GDI,'GetStockObject',W.HANDLE,C.c_int)
                old_pen=GDI.SelectObject(dc,GDI.GetStockObject(8))
                points=(W.POINT*3)(W.POINT(icon_x,icon_y),W.POINT(icon_x,icon_y+px(12)),W.POINT(icon_x+px(9),icon_y+px(6)))
                GDI.Polygon(dc,points,3);GDI.SelectObject(dc,old_pen);GDI.SelectObject(dc,old_brush)
            else:
                for offset in (0,6):
                    bar=W.RECT(icon_x+px(offset),icon_y,icon_x+px(offset+3),icon_y+px(12))
                    USER.FillRect(dc,C.byref(bar),self.brushes[5])
            if flags&0x10:
                focus=W.RECT(px(4),px(4),width-px(4),height-px(4));USER.DrawFocusRect(dc,C.byref(focus))
        finally:GDI.SelectObject(dc,previous)

    def close(self):
        for resource in [*self.fonts,*self.brushes]:
            if resource:GDI.DeleteObject(resource)
        self.fonts=[];self.brushes=[]
