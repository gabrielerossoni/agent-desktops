import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from agentdesktops.mailbox import Mailbox,signature


class MailboxTests(unittest.TestCase):
    def test_close_is_safe_before_start_and_after_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            box=Mailbox(Path(folder),b'local-test',lambda request:{})
            box.close();box.close()
            box=Mailbox(Path(folder),b'local-test',lambda request:{})
            box.start();box.close();box.close()

    def test_invalid_requests_are_discarded_without_a_completion_busy_loop(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);calls=[];box=Mailbox(path,b'local-test',lambda request:calls.append(request) or {})
            box.start()
            try:
                for index in range(8):(path/(f'{index:032x}'+'.request')).write_text('{"body":"invalid","mac":"wrong"}')
                time.sleep(.15)
                self.request(path,'e'*32)
                end=time.monotonic()+2
                while not calls and time.monotonic()<end:time.sleep(.01)
                self.assertEqual(calls,[{'check':True}])
                self.assertFalse(any((path/(f'{index:032x}'+'.request')).exists() for index in range(8)))
            finally:box.close()

    def test_idle_waits_instead_of_scanning_and_wakes_for_a_request(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);scans=[];original=Path.glob;calls=[]
            def counted(directory,pattern):
                if directory==path:scans.append(pattern)
                return original(directory,pattern)
            box=Mailbox(path,b'local-test',lambda request:calls.append(request) or {'ok':True})
            with patch.object(Path,'glob',counted):
                box.start()
                try:
                    time.sleep(.15);count=len(scans);time.sleep(.25)
                    self.assertLessEqual(len(scans)-count,1,'Idle mailbox is polling its directory')
                    self.request(path,'a'*32)
                    end=time.monotonic()+2
                    while not (path/('a'*32+'.response')).exists() and time.monotonic()<end:time.sleep(.01)
                    self.assertEqual(calls,[{'check':True}])
                    self.request(path,'a'*32);time.sleep(.1)
                    self.assertEqual(len(calls),1,'A claimed input request was replayed')
                finally:box.close()

    def test_completed_receipts_do_not_starve_new_requests(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);calls=[]
            for index in range(160):(path/(f'{index:032x}'+'.done')).touch()
            box=Mailbox(path,b'local-test',lambda request:calls.append(request) or {})
            box.start()
            try:
                self.request(path,'f'*32)
                end=time.monotonic()+2
                while not calls and time.monotonic()<end:time.sleep(.01)
                self.assertEqual(calls,[{'check':True}])
            finally:box.close()

    @staticmethod
    def request(path,nonce):
        body=json.dumps({'nonce':nonce,'time':time.time(),'request':{'check':True}})
        temporary=path/(nonce+'.tmp')
        temporary.write_text(json.dumps({'body':body,'mac':signature(b'local-test',body)}))
        temporary.replace(path/(nonce+'.request'))
