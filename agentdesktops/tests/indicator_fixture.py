"""An owned, full-monitor dark canvas keeps visual tests free of personal content."""
import ctypes as C
from ctypes import wintypes as W

from agentdesktops import native
from agentdesktops.indicator import WNDCLASS, WNDPROC, PAINT


def main():
    user, gdi, kernel = native.USER, native.GDI, native.KERNEL
    native.signature(kernel, 'GetConsoleWindow', W.HWND)
    assert not kernel.GetConsoleWindow(), 'A background GUI job must not open or inherit a console window'
    instance = kernel.GetModuleHandleW(None)
    brush = gdi.CreateSolidBrush(0x1C1C1C)
    font = gdi.CreateFontW(-24, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, 'Segoe UI')

    @WNDPROC
    def procedure(hwnd, message, wparam, lparam):
        if message == 0xF:
            paint, rect = PAINT(), W.RECT()
            dc = user.BeginPaint(hwnd, C.byref(paint))
            user.GetClientRect(hwnd, C.byref(rect))
            user.FillRect(dc, C.byref(rect), brush)
            gdi.SetTextColor(dc, 0xD4D4D4)
            gdi.SetBkMode(dc, 1)
            old = gdi.SelectObject(dc, font)
            text = 'Desktop di prova dell’agente'
            user.DrawTextW(dc, text, len(text), C.byref(rect), 0x25)
            gdi.SelectObject(dc, old)
            user.EndPaint(hwnd, C.byref(paint))
            return 0
        if message == 2:
            user.PostQuitMessage(0)
            return 0
        return user.DefWindowProcW(hwnd, message, wparam, lparam)

    name = 'AgentDesktops.IndicatorFixture'
    cls = WNDCLASS(0, procedure, 0, 0, instance, None, None, brush, None, name)
    assert user.RegisterClassW(C.byref(cls))
    hwnd = user.CreateWindowExW(0x08000008, name, 'AgentDesktops indicator fixture', 0x90000000,
        0, 0, user.GetSystemMetrics(0), user.GetSystemMetrics(1), None, None, instance, None)
    assert hwnd
    message = W.MSG()
    while user.GetMessageW(C.byref(message), None, 0, 0) > 0:
        user.TranslateMessage(C.byref(message))
        user.DispatchMessageW(C.byref(message))
    gdi.DeleteObject(font)
    gdi.DeleteObject(brush)


if __name__ == '__main__':
    main()
