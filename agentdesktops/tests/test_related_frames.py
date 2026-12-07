import unittest
from agentdesktops.observe import related_targets


class RelatedFrameTests(unittest.TestCase):
    def test_owner_chain_stays_within_owned_windows_and_preserves_z_order(self):
        windows=[{'hwnd':30,'owner':20},{'hwnd':20,'owner':10},{'hwnd':10,'owner':0},{'hwnd':99,'owner':999}]
        self.assertEqual(related_targets(windows,10),[10,30,20])
        self.assertEqual(related_targets(windows,20),[20,30,10])
        self.assertEqual(related_targets(windows,99),[99])
