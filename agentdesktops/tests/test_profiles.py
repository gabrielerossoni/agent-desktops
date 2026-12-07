from pathlib import Path
import tempfile
import unittest
from agentdesktops.profiles import chromium_arguments


class ProfileTests(unittest.TestCase):
    def test_external_personal_profile_and_cross_job_reuse_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);profile=root/'personal';profile.mkdir();(profile/'Local State').write_text('personal')
            with self.assertRaises(PermissionError):chromium_arguments(['--user-data-dir='+str(profile)],root/'state','job1','lease1')
            with self.assertRaises(PermissionError):chromium_arguments(['/USER-DATA-DIR='+str(profile)],root/'state','job1','lease1')
            with self.assertRaises(ValueError):chromium_arguments(['--profile-directory=../../personal'],root/'state','job1','lease1')
            profile=root/'dedicated'
            result=chromium_arguments(['--user-data-dir',str(profile)],root/'state','job1','lease1')
            self.assertIn('--user-data-dir='+str(profile.resolve()),result)
            self.assertTrue((profile/'.agentdesktops-profile.json').exists())
            with self.assertRaises(PermissionError):chromium_arguments(['--user-data-dir='+str(profile)],root/'state','job2','lease2')

    def test_duplicate_profile_flags_are_rejected_and_defaults_are_dedicated(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaises(ValueError):chromium_arguments(['--user-data-dir=x','--user-data-dir=y'],root,'job','lease')
            result=chromium_arguments([],root,'job','lease')
            self.assertIn('--user-data-dir='+str((root/'browser-profiles/lease').resolve()),result)
            self.assertIn('--disable-backgrounding-occluded-windows',result)
