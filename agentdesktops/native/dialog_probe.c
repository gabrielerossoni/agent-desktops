/* Disposable owned Win32 dialog fixture, MIT, for background capture qualification. */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>

static LRESULT CALLBACK procedure(HWND window,UINT message,WPARAM first,LPARAM second) {
    switch(message) {
    case WM_CREATE:
        CreateWindowW(L"BUTTON",L"Show owned dialog",WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_PUSHBUTTON,20,30,220,40,window,(HMENU)10,GetModuleHandleW(NULL),NULL);
        return 0;
    case WM_COMMAND:
        if(LOWORD(first)==10)PostMessageW(window,WM_APP+1,0,0);
        return 0;
    case WM_APP+1:
        MessageBoxW(window,L"This dialog belongs only to the background fixture.",L"Owned details",MB_OK);
        return 0;
    case WM_DESTROY:PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(window,message,first,second);
}
int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,LPWSTR command,int show) {
    WNDCLASSW type={0};type.hInstance=instance;type.lpfnWndProc=procedure;type.lpszClassName=L"AgentDesktops.OwnedDialogProbe";
    type.hCursor=LoadCursorW(NULL,IDC_ARROW);type.hbrBackground=(HBRUSH)(COLOR_WINDOW+1);
    if(!RegisterClassW(&type))return 1;
    HWND window=CreateWindowExW(WS_EX_NOACTIVATE|WS_EX_APPWINDOW,type.lpszClassName,L"AgentDesktops dialog fixture",WS_OVERLAPPEDWINDOW,80,80,520,340,NULL,NULL,instance,NULL);
    if(!window)return 2;
    ShowWindow(window,SW_SHOWNOACTIVATE);UpdateWindow(window);
    MSG message;while(GetMessageW(&message,NULL,0,0)>0){TranslateMessage(&message);DispatchMessageW(&message);}return 0;
}
