import unittest
from agentdesktops.input_actions import perform


class InputActionTests(unittest.TestCase):
    def setUp(self):self.sent=[];self.bounds={'x':40,'y':70,'width':300,'height':200}
    def send(self,action,**values):self.sent.append((action,values))

    def test_bad_path_or_point_does_not_press_a_modifier_or_mouse_button(self):
        for args in ({'path':[{'x':1,'y':2},{'x':300,'y':2}]},{'path':[]},{'x':1,'y':2,'end_x':3,'end_y':999}):
            with self.assertRaises(ValueError):perform('drag',{**args,'modifiers':['ctrl']},self.bounds,self.send)
            self.assertEqual(self.sent,[])

    def test_double_click_and_scoped_modifiers_release_even_after_failure(self):
        perform('click',{'x':2,'y':3,'click_count':2,'modifiers':['Control_L']},self.bounds,self.send)
        self.assertEqual(sum(a=='button' and v['pressed'] for a,v in self.sent),2)
        self.assertEqual(self.sent[0],('key',{'key':'ctrl','pressed':True}));self.assertEqual(self.sent[-1],('key',{'key':'ctrl','pressed':False}))
        sent=[]
        def fail(action,**values):
            sent.append((action,values))
            if action=='button' and values['pressed']:raise RuntimeError('uncertain')
        with self.assertRaises(RuntimeError):perform('click',{'x':1,'y':2,'modifiers':['ctrl']},self.bounds,fail)
        self.assertEqual(sent[-1],('key',{'key':'ctrl','pressed':False}))

    def test_scroll_origin_and_both_axes_use_the_same_owned_action(self):
        perform('scroll',{'x':2,'y':3,'delta_x':120,'delta_y':-240},self.bounds,self.send)
        self.assertEqual(self.sent,[('move_to',{'x':42,'y':73}),('wheel',{'delta':120,'axis':'horizontal'}),('wheel',{'delta':-240,'axis':'vertical'})])

    def test_bad_key_is_rejected_before_ctrl_down(self):
        with self.assertRaises(ValueError):perform('key',{'keys':['ctrl','not-a-key']},self.bounds,self.send)
        self.assertEqual(self.sent,[])
