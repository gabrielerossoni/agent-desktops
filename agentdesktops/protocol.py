"""Bounded stdio client for the existing supervised Rust routing engine."""
import json
import os
import queue
import subprocess
import threading
import time


class Engine:
    def __init__(self, executable, runtime, desktop_id, accessor, timeout=40, owner_hwnd=None):
        env = os.environ.copy()
        env["AGENTDESKTOPS_DESKTOP_ID"] = desktop_id
        env["AGENTDESKTOPS_ACCESSOR"] = str(accessor)
        if owner_hwnd is not None:
            env["AGENTDESKTOPS_OWNER_HWND"] = str(owner_hwnd)
        self.timeout = timeout
        self.pending = queue.Queue()
        self.serial = 0
        self.lock = threading.Lock()
        self.process = subprocess.Popen(
            [str(executable), "mcp", "--runtime", str(runtime)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.errors = []
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._stderr, daemon=True).start()
        try:
            self.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                      "clientInfo": {"name": "AgentDesktops", "version": "0.1.0"}})
            self._write({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except Exception:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait(timeout=5)
            raise

    def _read(self):
        try:
            for line in self.process.stdout:
                if len(line) > 32_000_000:
                    raise RuntimeError("Engine response exceeded the size limit")
                self.pending.put(json.loads(line))
        except Exception as error:
            self.pending.put({"fatal": str(error)})
        finally:
            self.pending.put({"fatal": "The input engine exited"})

    def _stderr(self):
        for line in self.process.stderr:
            self.errors.append(line.rstrip()[:1000])
            self.errors[:] = self.errors[-20:]

    def _write(self, message):
        self.process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.process.stdin.flush()

    def request(self, method, params):
        with self.lock:
            self.serial += 1
            request_id = self.serial
            self._write({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
            deadline = time.monotonic() + self.timeout
            while True:
                try:
                    response = self.pending.get(timeout=max(0, deadline - time.monotonic()))
                except queue.Empty:
                    self.process.kill()
                    raise TimeoutError("Input engine timed out; delivery is uncertain. Inspect the application before retrying.")
                if "fatal" in response:
                    raise RuntimeError(response["fatal"] + "; " + " | ".join(self.errors[-3:]))
                if response.get("id") != request_id:
                    continue
                if "error" in response:
                    raise RuntimeError(str(response["error"]))
                return response["result"]

    def tool(self, name, arguments=None):
        result = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            messages = [item.get("text", "") for item in result.get("content", [])]
            raise RuntimeError("; ".join(messages) or "Input engine rejected the command")
        return result

    def close(self):
        try:
            if self.process.poll() is None:
                self.tool("routing_stop")
        finally:
            try:
                self.process.stdin.close()
            except OSError:
                # Windows can report EINVAL while flushing a dead child's pipe.
                if self.process.poll() is None:
                    raise
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
