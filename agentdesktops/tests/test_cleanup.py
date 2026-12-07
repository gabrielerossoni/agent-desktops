import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from agentdesktops import native


class CleanupTests(unittest.TestCase):
    def test_locked_runtime_is_deferred_and_unknown_file_preserved(self):
        package=Path(__file__).resolve().parents[2]
        script=package/('CleanupRuntime.ps1' if (package/'release-layout.json').exists() else 'scripts/CleanupRuntime.ps1')
        native.signature(native.KERNEL,'CreateFileW',W.HANDLE,W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE)
        with tempfile.TemporaryDirectory() as folder:
            # Match the installer's canonical roots, including Windows 8.3 TEMP aliases.
            root=Path(folder).resolve();state=root/'state';state.mkdir();(state/'maintenance.lock').write_bytes(b'0')
            runtime=root/'versions/test';runtime.mkdir(parents=True)
            owned=runtime/'owned.dll';owned.write_bytes(b'own runtime')
            unknown=runtime/'user-document.txt';unknown.write_text('preserve')
            (state/'cleanup-plan.json').write_text(json.dumps({'root':str(root),'files':{str(owned):hashlib.sha256(owned.read_bytes()).hexdigest()}}))
            handle=native.KERNEL.CreateFileW(str(owned),0x80000000,1,None,3,0,None)
            self.assertNotEqual(handle,C.c_void_p(-1).value)
            def cleanup():
                result=subprocess.run(['powershell','-NoProfile','-NonInteractive','-File',str(script),'-InstallRoot',str(root),'-Once'],
                    capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=15)
                self.assertEqual(result.returncode,0,result.stderr)
                return json.loads((state/'cleanup-status.json').read_text(encoding='utf-8-sig'))
            try:self.assertEqual(cleanup()['pending'],1)
            finally:native.KERNEL.CloseHandle(handle)
            status=cleanup();self.assertTrue(status['finished'],status);self.assertFalse(owned.exists());self.assertEqual(unknown.read_text(),'preserve')
