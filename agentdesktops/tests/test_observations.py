import unittest
from agentdesktops.observations import Observations, public_elements


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.now=10.0
        self.cache=Observations(clock=lambda:self.now,ttl=30)
        self.bounds={'x':40,'y':70,'width':300,'height':200}

    def frame(self,**kwargs):
        return self.cache.record(100,23,'creation-1',self.bounds,**kwargs)

    def test_expired_replaced_or_invalidated_frame_is_rejected(self):
        first=self.frame()
        self.assertEqual(self.cache.require(first['id'],100,23,'creation-1',self.bounds)['id'],first['id'])
        self.frame()
        with self.assertRaisesRegex(RuntimeError,'observation'):self.cache.require(first['id'],100,23,'creation-1',self.bounds)
        second=self.frame();self.now+=31
        with self.assertRaisesRegex(RuntimeError,'expired'):self.cache.require(second['id'],100,23,'creation-1',self.bounds)
        current=self.frame();self.cache.invalidate()
        with self.assertRaisesRegex(RuntimeError,'observation'):self.cache.require(current['id'],100,23,'creation-1',self.bounds)

    def test_window_process_generation_and_geometry_must_all_match(self):
        item=self.frame()
        for hwnd,pid,token,bounds in [(101,23,'creation-1',self.bounds),(100,24,'creation-1',self.bounds),
                (100,23,'creation-2',self.bounds),(100,23,'creation-1',{**self.bounds,'x':41})]:
            with self.subTest(hwnd=hwnd,pid=pid,token=token,bounds=bounds):
                with self.assertRaises(RuntimeError):self.cache.require(item['id'],hwnd,pid,token,bounds)

    def test_element_indexes_are_bounded_and_do_not_accept_bool(self):
        item=self.frame(elements=[{'runtime_id':[1,2],'path':[0],'name':'Title','role':'Edit'}])
        stored=self.cache.require(item['id'],100,23,'creation-1',self.bounds)
        self.assertEqual(self.cache.element(stored,0)['runtime_id'],[1,2])
        for index in (-1,1,True,'0'):
            with self.assertRaises(ValueError):self.cache.element(stored,index)

    def test_recycled_hwnd_in_the_same_process_is_rejected(self):
        item=self.frame(generation=123)
        self.cache.require(item['id'],100,23,'creation-1',self.bounds,generation=123)
        for generation in (None,456):
            with self.assertRaisesRegex(RuntimeError,'generation'):
                self.cache.require(item['id'],100,23,'creation-1',self.bounds,generation=generation)

    def test_password_values_and_internal_paths_are_not_public(self):
        nodes=[{'name':'Secret','role':'Edit','value':'sensitive','is_password':True,'runtime_id':[1], 'path':[0]},
               {'name':'Title','role':'Edit','value':'hello','runtime_id':[2],'path':[1]}]
        public=public_elements(nodes)
        self.assertNotIn('sensitive',str(public));self.assertNotIn('Secret',str(public))
        self.assertNotIn('runtime_id',str(public));self.assertNotIn('path',str(public))
        self.assertEqual(public[1]['index'],1);self.assertEqual(public[1]['value'],'hello')
