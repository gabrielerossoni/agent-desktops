import json
import os
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock
from unittest.mock import patch
from contextlib import redirect_stdout
import io

from agentdesktops.protocol import Engine

ROOT = Path(__file__).resolve().parents[2]


class ProtocolTests(unittest.TestCase):
    def test_stdio_negotiation_and_bad_requests_never_start_broker(self):
        requests = [{'jsonrpc':'2.0','id':i,'method':'initialize','params':{'protocolVersion':v}}
                    for i,v in enumerate(['2024-11-05','2025-06-18','2025-11-25','unknown'])]
        requests += [{'jsonrpc':'2.0','method':'notifications/initialized'},
                     {'jsonrpc':'2.0','id':4,'method':'tools/call','params':{
                         'name':'agent_desktop','arguments':{'operation':'list','_session':{}}}},
                     {'jsonrpc':'2.0','id':5,'method':'ping'}]
        data = '{bad\n' + ''.join(json.dumps(r)+'\n' for r in requests)
        with tempfile.TemporaryDirectory() as directory:
            process = subprocess.run([sys.executable,str(ROOT/'agentdesktops-mcp.py')],
                input=data, capture_output=True, text=True, timeout=10, check=True,
                env={**os.environ,'AGENTDESKTOPS_STATE_DIR':directory})
            self.assertFalse(list(Path(directory).iterdir()))
        replies = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual(replies[0]['error']['code'],-32700)
        self.assertEqual([r['result']['protocolVersion'] for r in replies[1:5]],
                         ['2024-11-05','2025-06-18','2025-11-25','2025-11-25'])
        self.assertEqual(replies[5]['error']['code'],-32602)
        self.assertEqual(replies[6],{'jsonrpc':'2.0','id':5,'result':{}})

    def test_desktop_failure_requests_user_consent_without_running_fallback(self):
        from agentdesktops.server import rpc
        dispatch=Mock(side_effect=PermissionError('Application cannot be isolated'))
        reply=rpc({'jsonrpc':'2.0','id':5,'method':'tools/call','params':{
            'name':'agent_desktop','arguments':{'operation':'launch','executable':'app.exe'}}},dispatch)
        result=reply['result']
        self.assertTrue(result['isError'])
        fallback=result['structuredContent']['fallback']
        self.assertEqual(fallback['route'],'computer_use')
        self.assertTrue(fallback['requires_user_consent'])
        self.assertIn('desktop principale',fallback['question'])
        self.assertEqual(result['structuredContent']['error'],'Application cannot be isolated')
        dispatch.assert_called_once()

    def test_shutdown_wake_handles_a_broker_that_already_closed(self):
        from agentdesktops import server
        with patch.object(server, 'call', return_value={'stopping': True}), \
             patch.object(server, 'key', return_value=b'test'), \
             patch.object(server, 'Client', side_effect=EOFError), \
             patch.object(sys, 'argv', ['agentdesktops-mcp.py', '--stop']), \
             redirect_stdout(io.StringIO()) as output:
            server.main()
        self.assertIn('"stopping": true', output.getvalue())

    def test_dead_worker_pipe_error_does_not_prevent_release(self):
        engine = Engine.__new__(Engine)
        engine.process = Mock()
        engine.process.poll.return_value = 1
        engine.process.stdin.close.side_effect = OSError(22, "Invalid argument")
        engine.tool = Mock()
        engine.close()
        engine.tool.assert_not_called()
        engine.process.wait.assert_called_once()

    def exchange(self, requests):
        process = subprocess.run([sys.executable, str(ROOT / "agentdesktops-mcp.py")],
            input="\n".join(json.dumps(request) for request in requests) + "\n",
            text=True, encoding="utf-8", capture_output=True, timeout=10)
        self.assertEqual(process.returncode, 0, process.stderr)
        return [json.loads(line) for line in process.stdout.splitlines()]

    def test_initialization_and_tool_discovery_need_no_desktop(self):
        replies = self.exchange([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ])
        self.assertEqual(len(replies), 2)
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "AgentDesktops")
        self.assertEqual(replies[1]["result"]["tools"][0]["name"], "agent_desktop")

    def test_unsupported_method_returns_json_rpc_error(self):
        reply, = self.exchange([{"jsonrpc": "2.0", "id": 1, "method": "unsupported"}])
        self.assertEqual(reply["error"]["code"], -32601)

    def test_shutdown_is_unavailable_through_the_agent_tool(self):
        reply, = self.exchange([{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "agent_desktop", "arguments": {"operation": "shutdown"}}}])
        self.assertIn("error", reply)


if __name__ == "__main__":
    unittest.main()
