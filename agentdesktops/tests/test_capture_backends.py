import base64
import json
import unittest
from unittest.mock import Mock,patch
from agentdesktops.capture import scoped_capture

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aCFsAAAAASUVORK5CYII=')


class CaptureBackendTests(unittest.TestCase):
    def test_painted_border_on_blank_client_retries_with_scoped_wgc(self):
        blank=Mock(returncode=0,stdout=PNG,stderr=b'{"uniform":false,"flat_interior":true}')
        ready=Mock(returncode=0,stdout=PNG,stderr=b'{"uniform":false,"flat_interior":false}')
        with patch('agentdesktops.capture.subprocess.run',side_effect=[blank,ready]) as run:
            result=scoped_capture(self.job(),Mock())
        self.assertEqual(run.call_count,2)
        self.assertEqual(result['backend'],'wgc')
        self.assertFalse(result['quality']['flat_interior'])

    def job(self):
        job=Mock();job.selected=100;job.processes={10:'creation'};job.require_target.return_value=10;return job

    def test_explicit_wgc_has_scoped_payload_and_backend_metadata(self):
        job=self.job()
        with patch('agentdesktops.capture.subprocess.run',return_value=Mock(returncode=0,stdout=PNG,stderr=b'{"backend":"wgc","uniform":false}')) as run:
            result=scoped_capture(job,Mock(),backend='wgc')
        self.assertEqual(result['backend'],'wgc');self.assertEqual(json.loads(run.call_args.kwargs['input'])['pid'],10)
        self.assertEqual(job.require_target.call_count,2);self.assertEqual(base64.b64decode(result['content'][0]['data']),PNG)

    def test_failed_wgc_does_not_fall_back_to_global_screen_capture(self):
        with patch('agentdesktops.capture.subprocess.run',return_value=Mock(returncode=1,stdout=b'{"error":"no frame"}',stderr=b'')) as run:
            with self.assertRaises(RuntimeError):scoped_capture(self.job(),Mock(),backend='wgc')
            self.assertEqual(run.call_count,1)

    def test_unknown_backend_is_rejected_without_a_worker(self):
        with patch('agentdesktops.capture.subprocess.run') as run:
            with self.assertRaises(ValueError):scoped_capture(self.job(),Mock(),backend='desktop')
            run.assert_not_called()
