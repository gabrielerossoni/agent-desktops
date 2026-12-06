import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import patch

from agentdesktops.indicator import Indicator


class EscapeScopeTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('agentdesktops.indicator.USER')
        self.user = patcher.start()
        self.addCleanup(patcher.stop)
        self.user.GetClassNameW.side_effect = lambda _, name, count: setattr(name, 'value', 'OwnedApp')

    def make_indicator(self, current, state='running'):
        indicator = Indicator.__new__(Indicator)
        indicator.job = SimpleNamespace(desktop='owned-desktop', state=state)
        indicator.desktops = Mock()
        indicator.desktops.dll.GetCurrentDesktopNumber.return_value = 1
        indicator.desktops.dll.GetDesktopIdByNumber.return_value = current
        indicator._begin_action = Mock()
        return indicator

    def test_escape_on_personal_desktop_does_not_pause_background_jobs(self):
        indicator = self.make_indicator('personal-desktop')
        indicator._escape()
        indicator._begin_action.assert_not_called()

    def test_escape_on_owned_desktop_requests_pause(self):
        indicator = self.make_indicator('owned-desktop')
        indicator._escape()
        indicator._begin_action.assert_called_once_with(pause=True)

    def test_repeated_escape_never_resumes_a_paused_job(self):
        indicator = self.make_indicator('owned-desktop', 'paused')
        indicator._escape()
        indicator._begin_action.assert_not_called()

    def test_escape_closing_task_view_is_navigation(self):
        indicator = self.make_indicator('owned-desktop')
        self.user.GetClassNameW.side_effect = lambda _, name, count: setattr(name, 'value', 'XamlExplorerHostIslandWindow')
        indicator._escape()
        indicator._begin_action.assert_not_called()


if __name__ == '__main__':
    unittest.main()
