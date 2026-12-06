"""Read-only client capture for quarantined applications; no input attachment."""
import base64
import ctypes as C
from ctypes import wintypes as W
import json
import struct
import subprocess
import sys
import zlib
from . import native


def capture(hwnd):
    bounds=native.client_bounds(hwnd)
    width,height=bounds['width'],bounds['height']
    if not 0<width*height<=16_000_000:raise ValueError('Unsupported capture dimensions')
    G,U=native.GDI,native.USER
    native.signature(U,'GetDC',W.HDC,W.HWND)
    native.signature(U,'ReleaseDC',C.c_int,W.HWND,W.HDC)
    native.signature(U,'PrintWindow',W.BOOL,W.HWND,W.HDC,W.UINT)
    native.signature(G,'CreateCompatibleDC',W.HDC,W.HDC)
    native.signature(G,'CreateCompatibleBitmap',W.HBITMAP,W.HDC,C.c_int,C.c_int)
    native.signature(G,'SelectObject',W.HANDLE,W.HDC,W.HANDLE)
    native.signature(G,'DeleteObject',W.BOOL,W.HANDLE)
    native.signature(G,'DeleteDC',W.BOOL,W.HDC)
    native.signature(G,'GetDIBits',C.c_int,W.HDC,W.HBITMAP,W.UINT,W.UINT,C.c_void_p,C.c_void_p,W.UINT)
    source=U.GetDC(hwnd); dc=G.CreateCompatibleDC(source); bitmap=G.CreateCompatibleBitmap(source,width,height)
    old=G.SelectObject(dc,bitmap)
    try:
        if not U.PrintWindow(hwnd,dc,3):raise RuntimeError('The app did not provide a read-only capture')
        G.SelectObject(dc,old)
        info=struct.pack('<IiiHHIIiiII',40,width,-height,1,32,0,width*height*4,0,0,0,0)
        pixels=C.create_string_buffer(width*height*4)
        if not G.GetDIBits(dc,bitmap,0,height,pixels,C.c_char_p(info),0):raise C.WinError(C.get_last_error())
        raw=pixels.raw
        rows=b''.join(b'\0'+b''.join(bytes((raw[i+2],raw[i+1],raw[i],255)) for i in range(y*width*4,(y+1)*width*4,4)) for y in range(height))
        def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
        return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
    finally:
        G.SelectObject(dc,old);G.DeleteObject(bitmap);G.DeleteDC(dc);U.ReleaseDC(hwnd,source)


def scoped_capture(job,desktops,requested=None):
    hwnd=int(requested) if requested is not None else job.selected
    job.require_target(desktops,hwnd)
    process=subprocess.run([sys.executable,'-m','agentdesktops.capture',str(hwnd)],cwd=str(__import__('pathlib').Path(__file__).resolve().parent.parent),
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
    job.require_target(desktops,hwnd)
    if process.returncode:raise RuntimeError('Read-only capture failed; the preserved app may be inspected manually on its desktop')
    return {'content':[{'type':'image','mimeType':'image/png','data':base64.b64encode(process.stdout).decode()}]}


if __name__=='__main__':sys.stdout.buffer.write(capture(int(sys.argv[1])))
