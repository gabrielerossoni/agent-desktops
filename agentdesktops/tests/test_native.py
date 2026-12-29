import unittest
from unittest.mock import Mock, patch

from agentdesktops import native


class WindowInventoryTests(unittest.TestCase):
    def test_transient_desktop_lookup_requires_matching_guid(self):
        desktops = native.Desktops.__new__(native.Desktops)
        desktops.dll = Mock()
        identity = '351d501f-42ca-4b3b-b44b-af45131169dc'
        desktops.dll.GetDesktopNumberById.side_effect = [-1, 2, 3]
        desktops.dll.GetDesktopIdByNumber.side_effect = ['other', identity]
        with patch('agentdesktops.native.time.sleep'):
            self.assertEqual(desktops.number(identity), 3)
        desktops.dll.GetDesktopNumberById.side_effect = None
        desktops.dll.GetDesktopNumberById.return_value = 2
        desktops.dll.GetDesktopIdByNumber.side_effect = None
        desktops.dll.GetDesktopIdByNumber.return_value = 'other'
        with patch('agentdesktops.native.time.sleep'), self.assertRaises(RuntimeError):
            desktops.remove_if_empty(identity)
        desktops.dll.RemoveDesktop.assert_not_called()

    def test_renumbering_during_inventory_cancels_removal(self):
        desktops = native.Desktops.__new__(native.Desktops)
        desktops.dll = Mock()
        desktops.dll.GetCurrentDesktopNumber.return_value = 0
        desktops.number = Mock(side_effect=[1, 2])
        with patch('agentdesktops.native.windows',return_value=[]):
            self.assertFalse(desktops.remove_if_empty('owned'))
        desktops.dll.RemoveDesktop.assert_not_called()

    def test_default_desktop_adapter_rejects_programmatic_switches(self):
        desktops = native.Desktops.__new__(native.Desktops)
        desktops.allow_navigation, desktops.navigation_calls = False, 0
        desktops._go_to_number = Mock()
        with self.assertRaises(RuntimeError):
            desktops._visit_number(2)
        desktops._go_to_number.assert_not_called()
        self.assertEqual(desktops.navigation_calls, 0)

    def test_protoinput_internal_window_is_never_an_application_target(self):
        user = Mock()
        user.EnumWindows.side_effect = lambda callback, _: callback(123, 0)
        user.GetWindowThreadProcessId.side_effect = lambda _, pid: setattr(pid._obj, "value", 10) or 1
        user.GetWindowLongPtrW.return_value = 0
        user.GetClassNameW.side_effect = lambda _, name, size: setattr(name, "value", "PROTORAWINPUT") or 13
        with patch.object(native, "USER", user):
            self.assertEqual(native.windows({10}, include_hidden=True), [])
        user.GetWindowTextW.assert_not_called()


if __name__ == "__main__":
    unittest.main()
