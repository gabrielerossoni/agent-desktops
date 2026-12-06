#include <windows.h>
#include <stddef.h>

/* Private static Detours build: pair its allocation paths on the process heap.
   No C++ exception machinery is used; structured Windows SEH stays enabled. */
void *operator new(size_t size) { return HeapAlloc(GetProcessHeap(), 0, size ? size : 1); }
void *operator new[](size_t size) { return HeapAlloc(GetProcessHeap(), 0, size ? size : 1); }
void operator delete(void *pointer) noexcept { if (pointer) HeapFree(GetProcessHeap(), 0, pointer); }
void operator delete[](void *pointer) noexcept { if (pointer) HeapFree(GetProcessHeap(), 0, pointer); }
void operator delete(void *pointer, size_t) noexcept { if (pointer) HeapFree(GetProcessHeap(), 0, pointer); }
void operator delete[](void *pointer, size_t) noexcept { if (pointer) HeapFree(GetProcessHeap(), 0, pointer); }
