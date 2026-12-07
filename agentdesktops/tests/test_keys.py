import unittest
from agentdesktops.keys import normalize


class KeyTests(unittest.TestCase):
    def test_public_aliases_and_numpad(self):
        self.assertEqual(normalize(['Control_L','Shift_L','period']),['ctrl','shift','.'])
        self.assertEqual(normalize(['Return']),['enter'])
        self.assertEqual(normalize(['KP_0']),['numpad0'])
        self.assertEqual(normalize(['Control_L','greater']),['ctrl','shift','.'])
        for keys in (['Control_L','ctrl'],[''],[],['x']*9,['ctrl','not-a-key']):
            with self.assertRaises(ValueError):normalize(keys)
