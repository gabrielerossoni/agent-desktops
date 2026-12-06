"""Exercise the registered MCP command across independent stdio clients."""
import base64
import json
from pathlib import Path
import subprocess
import time
import tomllib
import uuid
import os
import sys

from agentdesktops import native
from agentdesktops.broker import ROOT


def main():
    settings = tomllib.loads((Path.home() / ".codex/config.toml").read_text(encoding="utf-8"))["mcp_servers"]["agent-desktops"]
    env=os.environ.copy()
    source='--source' in sys.argv
    if source:
        settings={'enabled':True,'command':sys.executable,'args':[str(ROOT/'agentdesktops-mcp.py')]}
        data=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex
        env.update(AGENTDESKTOPS_STATE_DIR=str(data),AGENTDESKTOPS_EXCHANGE_DIR=str(data/'exchange'))
    assert settings.get("enabled", True)
    activity = "acceptance-mcp-" + uuid.uuid4().hex[:8]
    evidence = ROOT / "data/agentdesktops/acceptance"
    report = evidence / "mcp-native-report.json"
    receipt = {"passed": False}
    command = None
    windows = []

    def exchange(arguments):
        frames = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "agent_desktop", "arguments": arguments}},
        ]
        result = subprocess.run([settings["command"], *settings["args"]],
            input="\n".join(json.dumps(frame) for frame in frames) + "\n", encoding="utf-8",
            text=True, capture_output=True, timeout=70, creationflags=subprocess.CREATE_NO_WINDOW,env=env)
        assert result.returncode == 0, result.stderr
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        assert responses[0]["result"]["serverInfo"]["name"] == "AgentDesktops"
        reply = responses[-1]["result"]
        return reply

    try:
        failed = exchange({"operation": "launch", "activity": activity + "-missing", "label": "Collaudo errore avvio",
                           "executable": str(ROOT / "nonexistent-agentdesktops.exe")})
        assert failed["isError"]
        failed_job = failed["structuredContent"]["job"]
        exchange({"operation": "release", "activity": failed_job["activity"], "lease": failed_job["lease"]})
        launched = exchange({"operation": "launch", "activity": activity, "label": "Collaudo ingresso MCP",
            "executable": str(ROOT / "target/release/protoinputmultiplex.exe"),
            "arguments": ["probe", "--automation", "--native-controls-fixture", "--report", str(report)]})
        if launched.get('isError') and launched.get('structuredContent',{}).get('job'):
            job=launched['structuredContent']['job'];command={'activity':activity,'lease':job['lease']}
        assert not launched.get("isError"), launched
        job = launched["structuredContent"]["job"]
        windows = launched["structuredContent"]["windows"]
        command = {"activity": activity, "lease": job["lease"]}
        observed = exchange({**command, "operation": "observe"})
        assert observed["structuredContent"]["job"]["state"] == "running"
        image = next(item for item in observed["content"] if item["type"] == "image")
        (evidence / "mcp.png").write_bytes(base64.b64decode(image["data"]))
        for arguments in ({"operation": "click", "x": 260, "y": 70}, {"operation": "type", "text": "MCP_OK"}):
            reply = exchange({**command, **arguments})
            assert not reply.get("isError"), reply
        deadline = time.monotonic() + 5
        while True:
            time.sleep(.1)
            texts = json.loads(report.read_text())["keyboard_focus_fixture"]["edit_text"]
            if texts[1] == "MCP_OK":
                break
            if time.monotonic() >= deadline:
                raise AssertionError(texts)
        wrong = exchange({**command, "lease": "stale", "operation": "type", "text": "INVALID"})
        assert wrong.get("isError") and "job" not in wrong["structuredContent"]
        assert not exchange({**command, "operation": "pause"}).get("isError")
        assert exchange({**command, "operation": "observe"})["structuredContent"]["job"]["state"] == "paused"
        assert not exchange({**command, "operation": "resume"}).get("isError")
        released = exchange({**command, "operation": "release"})
        assert released["structuredContent"]["applications"] == "preserved"
        assert all(native.USER.IsWindow(window["hwnd"]) for window in windows)
        receipt.update(passed=True, registered_command=not source,candidate_command=source, reconnect_across_clients=True,
            native_text=texts[1], inactive_capture=True, failed_launch_retained_lease=True,
            stale_lease_rejected=True, release_preserved_app=True)
    finally:
        active = exchange({'operation':'list'})['structuredContent']['jobs']
        if command and any(job["activity"] == activity for job in active):
            exchange({**command, "operation": "release"})
        for window in windows:
            hwnd = window["hwnd"]
            if native.USER.IsWindow(hwnd) and native.window_pid(hwnd) == window["pid"]:
                native.USER.PostMessageW(hwnd, 0x10, 0, 0)
        time.sleep(.3)
        if command:
            desktops = native.Desktops(ROOT / ".tools/downloads/VirtualDesktopAccessor.dll")
            try:
                desktops.remove_if_empty(job["desktop"])
            except RuntimeError:
                pass
        (evidence / "mcp.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt))
        if source:subprocess.run([sys.executable,str(ROOT/'agentdesktops-mcp.py'),'--stop'],env=env,
            capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW,check=True)


if __name__ == "__main__":
    main()
