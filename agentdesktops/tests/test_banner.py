import unittest
from unittest.mock import patch
from agentdesktops.banner import BannerPainter,GDI,USER


class BannerTests(unittest.TestCase):
    def test_busy_paint_does_not_reverse_the_operation_when_state_commits(self):
        painter=BannerPainter();painter.set_scale(1)
        dc=GDI.CreateCompatibleDC(None)
        try:
            with patch.object(USER,'DrawTextW',wraps=USER.DrawTextW) as draw:
                painter.paint(dc,400,48,'Controllo fatture','running',True)
                painter.paint(dc,400,48,'Controllo fatture','paused',True)
            self.assertEqual([draw.call_args_list[i].args[1] for i in (1,4)],['Operazione in corso…']*2)
        finally:GDI.DeleteDC(dc);painter.close()
