import unittest
from unittest.mock import Mock, patch

from agentdesktops import native


class WindowInventoryTests(unittest.TestCase):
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
