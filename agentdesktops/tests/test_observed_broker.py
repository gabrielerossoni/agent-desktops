import threading
import unittest
from unittest.mock import Mock,patch
from agentdesktops.broker import Broker,Job


class ObservedBrokerTests(unittest.TestCase):
    def setUp(self):
        self.broker=Broker.__new__(Broker);self.job=Job('owned','Owned','desktop')
        self.job.processes={10:'creation'};self.job.owned_windows={100:10};self.job.selected=100
        self.broker.jobs={'owned':self.job};self.broker.store_lock=threading.RLock()
        self.broker.save=Mock();self.broker.desktops=Mock();self.broker.select=Mock()
        self.broker.refresh=Mock(return_value=[{'hwnd':100,'pid':10,'client':{'x':5,'y':7,'width':300,'height':200}}])
        self.bounds={'x':5,'y':7,'width':300,'height':200}
        self.bounds_patch=patch('agentdesktops.native.client_bounds',return_value=self.bounds);self.bounds_patch.start();self.addCleanup(self.bounds_patch.stop)
        self.generation_patch=patch('agentdesktops.native.window_generation',return_value=123);self.generation_patch.start();self.addCleanup(self.generation_patch.stop)

    def call(self,op,**args):return self.broker.dispatch({'operation':op,'activity':self.job.activity,'lease':self.job.lease,**args})

    def test_accessibility_only_observation_does_not_initialize_input_worker(self):
        with patch('agentdesktops.accessibility.request',return_value={'nodes':[{'role':'Edit','name':'Title','runtime_id':[1],'path':[],'automation_id':'title'}]}) as request:
            result=self.call('observe',capture=False,include_text=True)
        self.assertIn('[0]',result['accessibility']['tree']);self.assertIn('observation_id',result)
        self.broker.select.assert_not_called();request.assert_called_once()

    def test_stale_action_is_rejected_before_backend_selection(self):
        with self.assertRaisesRegex(RuntimeError,'observation'):self.call('click',x=1,y=2,observation_id='old')
        self.broker.select.assert_not_called()

    def test_value_action_uses_observed_element_then_invalidates_frame(self):
        element={'name':'Title','role':'Edit','runtime_id':[1,2],'path':[0],'automation_id':'title'}
        frame=self.job.observations.record(100,10,'creation',self.bounds,elements=[element],generation=123)
        with patch('agentdesktops.accessibility.request',return_value={'ok':True}) as request:
            self.call('set_value',observation_id=frame['id'],element_index=0,value='changed')
        self.assertEqual(request.call_args.args[0]['element'],element)
        self.assertEqual(request.call_args.args[0]['value'],'changed');self.broker.select.assert_not_called()
        with self.assertRaises(RuntimeError):self.job.observations.require(frame['id'],100,10,'creation',self.bounds)

    def test_password_and_missing_observation_never_reach_provider(self):
        for with_frame in (False,True):
            self.job.state='running'
            frame=self.job.observations.record(100,10,'creation',self.bounds,elements=[{'is_password':True}],generation=123)
            with patch('agentdesktops.accessibility.request') as request:
                with self.assertRaises(RuntimeError):self.call('set_value',element_index=0,value='secret',**({'observation_id':frame['id']} if with_frame else {}))
                request.assert_not_called()

    def test_successful_action_can_close_its_owned_dialog(self):
        element={'name':'OK','role':'Button','runtime_id':[1,2],'path':[0],'automation_id':'ok'}
        frame=self.job.observations.record(100,10,'creation',self.bounds,elements=[element],generation=123)
        with patch('agentdesktops.accessibility.request',return_value={'ok':True,'target_closed':True}),patch('agentdesktops.native.USER.IsWindow',return_value=False):
            result=self.call('secondary_action',observation_id=frame['id'],element_index=0,action='Invoke')
        self.assertTrue(result['target_closed']);self.assertEqual(self.job.state,'running')

    def test_async_dialog_close_during_post_validation_is_acknowledged(self):
        frame=self.job.observations.record(100,10,'creation',self.bounds,elements=[{'name':'OK','role':'Button'}],generation=123)
        with patch.object(self.job,'require_target',side_effect=[10,OSError('desktop no longer registered')]),patch('agentdesktops.accessibility.request',return_value={'ok':True}),patch('agentdesktops.native.USER.IsWindow',side_effect=[True,False,False]):
            result=self.call('secondary_action',observation_id=frame['id'],element_index=0,action='Invoke')
        self.assertTrue(result['target_closed']);self.assertEqual(self.job.state,'running')

    def test_refresh_pause_stops_uia_mutation_before_provider(self):
        frame=self.job.observations.record(100,10,'creation',self.bounds,elements=[{'name':'Title','role':'Edit'}],generation=123)
        def quarantined(_job):
            self.job.state='paused';self.job.recovery_required=True
        self.broker.refresh.side_effect=quarantined
        with patch('agentdesktops.accessibility.request') as provider:
            with self.assertRaisesRegex(RuntimeError,'paused'):self.call('set_value',observation_id=frame['id'],element_index=0,value='must not run')
            provider.assert_not_called()
