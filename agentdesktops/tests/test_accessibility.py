import json
import subprocess
import unittest
from unittest.mock import Mock,patch
from agentdesktops.accessibility import request,describe


class AccessibilityTests(unittest.TestCase):
    def test_worker_is_bounded_hidden_and_payload_is_stdin_not_arguments(self):
        payload={'hwnd':12,'pid':34,'creation':'56','operation':'set_value','value':'private text'}
        with patch('agentdesktops.accessibility.subprocess.run',return_value=Mock(returncode=0,stdout=b'{"ok":true}',stderr=b'')) as run:
            self.assertTrue(request(payload)['ok'])
        args,kwargs=run.call_args
        self.assertNotIn('private text',' '.join(args[0]));self.assertEqual(json.loads(kwargs['input']),payload)
        self.assertLessEqual(kwargs['timeout'],12);self.assertEqual(kwargs['creationflags'],subprocess.CREATE_NO_WINDOW)

    def test_provider_failure_never_falls_back_to_input(self):
        with patch('agentdesktops.accessibility.subprocess.run',return_value=Mock(returncode=1,stdout=b'{"error":"provider unavailable"}',stderr=b'')):
            with self.assertRaisesRegex(RuntimeError,'provider unavailable'):request({'operation':'snapshot'})

    def test_description_has_indexes_and_no_password_value_or_runtime_ids(self):
        result=describe({'nodes':[{'name':'value','role':'Edit','value':'hello','runtime_id':[1],'path':[0],'depth':1},
                                  {'name':'secret','role':'Edit','value':'hidden','is_password':True,'runtime_id':[2],'path':[1],'depth':1}]})
        self.assertIn('[0]',result['tree']);self.assertIn('hello',result['tree'])
        self.assertNotIn('hidden',str(result));self.assertNotIn('secret',str(result));self.assertNotIn('runtime_id',str(result))
