"""Job-scoped orchestration around the existing virtual-input engine."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import uuid

from . import native
from .protocol import Engine
from .state_io import atomic


ROOT = Path(__file__).resolve().parent.parent


class JobOperationError(RuntimeError):
    def __init__(self, message, job):
        super().__init__(message)
        self.job = job


def validate_activity(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", value) is None:
        raise ValueError("activity must contain 1–100 letters, digits, dots, underscores or hyphens")
    return value


def validate_point(x, y, bounds):
    if type(x) is not int or type(y) is not int or not (0 <= x < bounds["width"] and 0 <= y < bounds["height"]):
        raise ValueError("Coordinates must be integer pixels inside the selected client screenshot")
    return x, y


def validate_label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Provide the work's descriptive desktop name in label")
    value = " ".join(value.split())
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("The desktop name cannot contain control characters")
    return value[:64]


@dataclass
class Job:
    activity: str
    label: str
    desktop: str
    lease: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: str = "running"
    processes: dict = field(default_factory=dict)
    owned_windows: dict = field(default_factory=dict)
    selected: int | None = None
    engine: object = None
    engine_pids: tuple = ()
    engine_selected: int | None = None
    engine_owner: int | None = None
    error: str | None = None
    restored: bool = False
    application_focus: str = "compatibility"
    indicator: object = None
    launch_guards: dict = field(default_factory=dict, repr=False)
    process_trees: list = field(default_factory=list, repr=False)
    recovery_required: bool = False
    lock: object = field(default_factory=threading.RLock, repr=False)

    def require_lease(self, lease):
        if lease != self.lease:
            raise RuntimeError("Stale or missing job lease. Inspect the active jobs before continuing.")

    def require_active(self):
        if self.state != "running":
            raise RuntimeError("Job input is unavailable while " + self.state + ". Explicitly resume after inspection.")

    def require_target(self, desktops, hwnd):
        pid = self.owned_windows.get(hwnd)
        if pid is None or pid not in self.processes:
            raise RuntimeError("The target window does not belong to this job")
        desktops.require_window(hwnd, pid, self.processes[pid], self.desktop)
        return pid

    def metadata(self, include_lease=True):
        result = {"activity": self.activity, "label": self.label, "desktop": self.desktop,
                "lease": self.lease, "state": self.state, "processes": dict(self.processes),
                "selected": self.selected, "error": self.error, "application_focus": self.application_focus}
        result['guardians'] = [str(tree.directory) for tree in self.process_trees]
        result['recovery_required'] = self.recovery_required
        if not include_lease:
            result.pop("lease")
        return result


class Broker:
    def __init__(self, root=ROOT, desktops=None, engine_factory=Engine, indicators=True, data_dir=None, allow_navigation=False):
        self.root = Path(root)
        self.accessor = self.root / ".tools/downloads/VirtualDesktopAccessor.dll"
        self.executable = self.root / "target/release/protoinputmultiplex.exe"
        if not (self.executable.parent / "agentdesktops-ready").exists():
            self.executable = self.root / "target/debug/protoinputmultiplex.exe"
        self.runtime = self.root / ".tools/upstream-runtime/runtime"
        if (self.root/'release-layout.json').exists():
            self.accessor = self.root/'runtime/VirtualDesktopAccessor.dll'
            self.executable = self.root/'runtime/protoinputmultiplex.exe'
            self.runtime = self.root/'runtime/native'
        self.data = Path(data_dir or os.environ.get('AGENTDESKTOPS_STATE_DIR') or self.root/'data/agentdesktops')
        self.data.mkdir(parents=True, exist_ok=True)
        self.desktops = desktops or native.Desktops(self.accessor, allow_navigation=allow_navigation)
        self.engine_factory = engine_factory
        self.indicators = indicators
        self.jobs = {}
        self.store_lock = threading.RLock()
        self.accepting = True
        from .retired import RetiredDesktops
        self.retired=RetiredDesktops(self.data,self.desktops)
        self._restore()

    def _restore(self):
        path = self.data / "jobs.json"
        if not path.exists():
            return
        for item in json.loads(path.read_text(encoding="utf-8")):
            job = Job(item["activity"], item["label"], item["desktop"], lease=item["lease"])
            job.state = "paused"
            job.restored = True
            job.processes = {int(pid): token for pid, token in item["processes"].items()}
            job.application_focus = item.get("application_focus", "compatibility")
            job.selected = item.get("selected")
            job.recovery_required = item.get('recovery_required', False)
            job.error = "Recovered after broker restart. Inspect the applications and explicitly resume."
            from .guardian import Guardian
            for directory in item.get('guardians', []):
                try:
                    tree = Guardian(self.root, directory, reconnect=True)
                    job.process_trees.append(tree)
                except (OSError, RuntimeError):
                    job.error = 'Recovered without a live guardian. Inspect and explicitly resume to rearm protection.'
            self.jobs[job.activity] = job

    def save(self):
        with self.store_lock:
            atomic(self.data / 'jobs.json', json.dumps([job.metadata() for job in self.jobs.values()], indent=2))

    def stop_if_idle(self):
        with self.store_lock:
            if self.jobs:
                raise RuntimeError('Active or paused jobs exist; maintenance was refused')
            self.accepting = False
            return {'stopping': True}

    def acquire(self, activity, label, lease):
        validate_activity(activity)
        with self.store_lock:
            if not self.accepting:
                raise RuntimeError('AgentDesktops is stopping for maintenance')
            existing = self.jobs.get(activity)
            if existing is not None:
                existing.require_lease(lease)
                return existing
            if lease is not None:
                raise RuntimeError("The requested job was released")
            label = validate_label(label)
            desktop = self.desktops.create(label)
            job = Job(activity, label, desktop)
            self.jobs[activity] = job
            self.save()
        if self.indicators:
            from .indicator import Indicator
            try:
                job.indicator = Indicator(self.desktops, job, lambda: self.toggle(job.activity, job.lease),
                    lambda: self.dispatch({'operation': 'pause', 'activity': job.activity, 'lease': job.lease}))
            except Exception as error:
                job.state, job.error = "failed", str(error)
                self.save()
                raise JobOperationError(str(error), job.metadata()) from error
        return job

    def refresh(self, job):
        self.desktops.number(job.desktop)
        if job.engine is not None and job.engine.process.poll() is not None:
            self.retire_worker(job)
        for tree in job.process_trees:
            for pid, token, guard in tree.drain():
                job.processes[pid] = token
                job.launch_guards[pid] = guard
            if tree.error:
                job.state='paused'
                raise RuntimeError(tree.error)
        for guard in job.launch_guards.values():
            if guard.host.poll() is not None:
                try:
                    native.require_identity(guard.process.pid, str(guard.config.creation))
                except (OSError, RuntimeError):
                    continue
                raise RuntimeError("The application's visibility guard stopped. Pause and inspect this job.")
        live = {}
        for pid, token in job.processes.items():
            try:
                native.require_identity(pid, token)
                live[pid] = token
            except OSError:
                continue
            except RuntimeError:
                continue
        # Parenthood alone is not a preparation ticket. Windows may associate
        # system console hosts with the app; never adopt/inject those on restore.
        job.processes = {pid:token for pid,token in live.items() if pid in job.launch_guards} if job.launch_guards else live
        for pid,guard in list(job.launch_guards.items()):
            if pid not in live:
                guard.close()
                del job.launch_guards[pid]
        visible = []
        for window in native.windows(job.processes):
            hwnd = window["hwnd"]
            guard = job.launch_guards.get(window['pid'])
            unassigned = guard is not None and native.USER.GetPropW(hwnd,'AgentDesktops.Guard.Assigned') != guard.cookie
            if job.owned_windows.get(hwnd) != window['pid'] or unassigned:
                if job.restored and window['pid'] not in job.launch_guards and self.desktops.window_desktop(hwnd) != job.desktop:
                    raise RuntimeError("A recovered application left its assigned desktop")
                guard = job.launch_guards.get(window["pid"])
                if guard is not None:
                    deadline = time.monotonic() + 3
                    prepared = False
                    while True:
                        try:
                            self.desktops.move(hwnd, job.desktop)
                            break
                        except (OSError, RuntimeError):
                            if not prepared:
                                guard.prepare_view(hwnd)
                                prepared = True
                            if time.monotonic() >= deadline:
                                raise
                            time.sleep(0.02)
                    guard.assigned(hwnd, self.desktops, job.desktop)
                else:
                    if self.desktops.window_desktop(hwnd) != job.desktop:
                        native.USER.ShowWindow(hwnd, 0)
                        raise RuntimeError("An unguarded launcher/child window was rejected. Launch the actual GUI executable directly.")
                job.owned_windows[hwnd] = window["pid"]
            job.require_target(self.desktops, hwnd)
            window["client"] = native.client_bounds(hwnd)
            visible.append(window)
        available = [window for window in visible if window["enabled"]]
        if job.selected not in {window["hwnd"] for window in available}:
            job.selected = available[0]["hwnd"] if available else None
        return visible

    def retire_worker(self, job):
        old, job.engine = job.engine, None
        if old is not None:
            old.close()
        job.engine_pids, job.engine_owner, job.engine_selected = (), None, None
        job.state, job.error = 'paused', 'The input worker exited. Inspect the application and explicitly resume.'
        job.recovery_required = True
        job.error = 'The input worker terminated during attachment. The app is preserved for saving; release this job and restart the app before new virtual input.'
        for guard in job.launch_guards.values():guard.set_interactive(True)
        self.save()

    def recover(self, job):
        """Rearm only retained process identities; never adopt personal windows."""
        from .guardian import Guardian
        if not job.process_trees and job.processes:
            tree = Guardian(self.root, self.data/'guardians'/uuid.uuid4().hex, attachments=job.processes)
            job.process_trees.append(tree)
        self.refresh(job)
        guards = {}
        try:
            for pid in set(job.owned_windows.values()) & set(job.processes):
                guard = job.launch_guards[pid]
                guards[pid] = guard
                guard.set_interactive(True)
                for hwnd, owner in job.owned_windows.items():
                    if owner == pid and native.USER.IsWindow(hwnd):
                        guard.adopt(hwnd, self.desktops, job.desktop)
            if self.indicators and job.indicator is None:
                from .indicator import Indicator
                job.indicator = Indicator(self.desktops, job, lambda: self.toggle(job.activity, job.lease),
                    lambda: self.dispatch({'operation': 'pause', 'activity': job.activity, 'lease': job.lease}))
        except Exception:
            for guard in guards.values():
                guard.close()
            raise
        job.launch_guards.update(guards)
        job.restored = False

    def launch(self, job, executable, arguments):
        job.require_active()
        if not isinstance(executable, str) or not executable or not isinstance(arguments, list) or not all(isinstance(arg, str) for arg in arguments):
            raise ValueError("Supply an executable and a list of string arguments")
        if Path(executable).name.lower() in ("brave.exe", "chrome.exe", "msedge.exe"):
            # Native Win+Tab desktops cloak inactive windows. Chromium otherwise
            # suspends their renderer, leaving a valid page blank in PrintWindow.
            for flag in ('--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding',
                         '--no-first-run','--no-default-browser-check'):
                if flag not in arguments:arguments=[*arguments,flag]
            if not any(arg.startswith("--user-data-dir=") for arg in arguments):
                profile = self.data / "browser-profiles" / job.lease
                arguments = ["--user-data-dir=" + str(profile), "--no-first-run", "--no-default-browser-check", *arguments]
        if "--native-controls-fixture" in arguments and Path(executable).name == self.executable.name:
            job.application_focus = "native_controls"
        log_path = self.data / (uuid.uuid4().hex + ".app.log")
        from .guardian import Guardian
        tree = Guardian(self.root, self.data/'guardians'/uuid.uuid4().hex, [executable, *arguments], log_path)
        job.process_trees.append(tree)
        process = tree.process
        try:
            token = native.creation_token(process.pid)
        except OSError:
            raise RuntimeError("Application exited before it could be assigned. It may have reused an existing personal instance.")
        job.processes[process.pid] = token
        native.USER.WaitForInputIdle(int(process._handle), 3000)
        self.save()
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            found = self.refresh(job)
            matching = [window for window in found if window["pid"] == process.pid]
            if matching:
                job.selected = matching[0]["hwnd"]
                self.save()
                return matching
            if process.poll() is not None:
                raise RuntimeError("Application exited without an owned window. Existing personal instances were not adopted.")
            time.sleep(0.1)
        raise RuntimeError("No guarded application window appeared within 12 seconds. Inspect this job before launching again.")

    def ensure_engine(self, job):
        pids = tuple(sorted(set(job.owned_windows.values()) & set(job.processes)))
        if job.engine is not None and job.engine_pids == pids and job.engine_owner == job.selected:
            return job.engine
        if job.engine is not None:
            old, job.engine = job.engine, None
            old.close()
        if not self.executable.is_file() or not (self.runtime / "ProtoInputLoader64.dll").is_file():
            raise RuntimeError("Run scripts/build-agentdesktops.ps1 and prepare the native runtime first")
        owner = job.selected
        engine = self.engine_factory(self.executable, self.runtime, job.desktop, self.accessor, owner_hwnd=owner)
        try:
            engine.tool("routing_start", {"users": [job.label], "allowed_pids": list(pids),
                        "mode": "concurrent", "multi_keyboard": True,
                        "initial_keyboard": [{"enabled": True, "focus": "focused", "application_focus": job.application_focus}]})
        except Exception:
            engine.close()
            raise
        job.engine = engine
        job.engine_pids = pids
        job.engine_selected = None
        job.engine_owner = owner
        return engine

    def select(self, job, requested):
        # Restore the visibility hooks before attaching a new input backend.
        if job.restored:
            self.recover(job)
        self.refresh(job)
        hwnd = int(requested) if requested is not None else job.selected
        if hwnd is None:
            raise RuntimeError("The job has no available application window")
        pid = job.require_target(self.desktops, hwnd)
        job.selected = hwnd
        engine = self.ensure_engine(job)
        if job.engine_selected != hwnd:
            try:
                engine.tool("routing_input", {"action": "select_window", "user": 0, "pid": pid,
                                             "hwnd": hwnd, "creation_token": job.processes[pid]})
            finally:
                # New workers need a target before pausing; no input is sent.
                if job.state == "paused":
                    engine.tool("routing_input", {"action": "pause"})
            job.engine_selected = hwnd
        job.selected = hwnd
        return engine, hwnd

    def toggle(self, activity, lease):
        job = self.jobs[activity]
        operation = "resume" if job.state == "paused" else "pause"
        return self.dispatch({"operation": operation, "activity": activity, "lease": lease})

    def dispatch(self, arguments):
        operation = arguments.get("operation")
        if operation == "list":
            with self.store_lock:
                jobs = [job.metadata(include_lease=False) for job in self.jobs.values()]
            return {"jobs": jobs, "windows": self.desktops.inspect()}
        activity = validate_activity(arguments.get("activity"))
        if operation == "launch":
            job = self.acquire(activity, arguments.get("label"), arguments.get("lease"))
        else:
            job = self.jobs.get(activity)
            if job is None:
                raise RuntimeError("Unknown activity. Launch its application first.")
            job.require_lease(arguments.get("lease"))
        with job.lock:
            with self.store_lock:
                if self.jobs.get(activity) is not job or job.state == "released":
                    raise RuntimeError("The job was released before this request could run")
            if job.state == "releasing" and operation != "release":
                raise RuntimeError("The job is completing release; inspect or retry release")
            try:
                return self._perform(job, operation, arguments)
            except Exception as error:
                job.error = str(error)
                if operation in ("click", "move", "type", "key", "scroll", "drag"):
                    job.state = "paused"
                    job.engine_selected = None
                    if job.engine is not None:
                        try:
                            job.engine.tool("routing_input", {"action": "pause"})
                        except Exception:
                            pass
                    for guard in job.launch_guards.values():
                        guard.set_interactive(True)
                self.save()
                raise JobOperationError(str(error), job.metadata()) from error

    def _perform(self, job, operation, arguments):
        if operation == "launch":
            launched = self.launch(job, arguments.get("executable"), arguments.get("arguments", []))
            return {"job": job.metadata(), "windows": launched, "coordinates": "client screenshot pixels"}
        if operation in ("pause", "resume"):
            if operation == "resume":
                if job.recovery_required:
                    raise RuntimeError(job.error or 'Restart the application after an uncommitted input-worker exit')
                self.desktops.number(job.desktop)
                if any(tree.error or tree.host_ref.poll() is not None for tree in job.process_trees):
                    for tree in job.process_trees:tree.retire()
                    job.process_trees.clear()
                    for guard in job.launch_guards.values():guard.close()
                    job.launch_guards.clear()
                    job.restored=True
                if job.restored:
                    self.recover(job)
            if job.engine is not None:
                job.engine.tool("routing_input", {"action": operation})
            if operation == "pause":
                job.engine_selected = None
            for guard in job.launch_guards.values():
                guard.set_interactive(operation == "pause")
            job.state = "paused" if operation == "pause" else "running"
            job.error = None
            self.save()
            return {"job": job.metadata()}
        if operation == "release":
            job.state = "releasing"
            # Failure must not make cleanup unreachable. Known apps remain on
            # their assigned desktop; guard shutdown hides unassigned windows.
            try:self.refresh(job)
            except (OSError,RuntimeError) as error:job.error=str(error)
            for tree in job.process_trees:
                tree.close()
            job.process_trees.clear()
            if job.engine is not None:
                job.engine.close()
                job.engine = None
            for guard in job.launch_guards.values():
                guard.close()
            job.launch_guards.clear()
            if job.indicator:
                job.indicator.close()
            with self.store_lock:
                self.retired.retain(job)
                job.state = "released"
                del self.jobs[job.activity]
                self.save()
            try:
                removed = job.desktop in self.retired.collect({j.desktop for j in list(self.jobs.values())})
            except (OSError, RuntimeError):
                removed = False
            return {"released": job.activity, "applications": "preserved", "desktop": job.desktop,
                    "empty_desktop_removed": removed}
        if operation == "observe":
            if job.restored:self.recover(job)
            found = self.refresh(job)
            response = {"job": job.metadata(), "windows": found, "coordinates": "client screenshot pixels"}
            if found and arguments.get("capture", True):
                if job.recovery_required:
                    from .capture import scoped_capture
                    response['capture'] = scoped_capture(job, self.desktops, arguments.get('window'))
                    return response
                engine, _ = self.select(job, arguments.get("window"))
                response["capture"] = engine.tool("routing_capture", {"user": 0, "return_image": True})
            return response
        if operation not in ("click", "move", "type", "key", "scroll", "drag"):
            raise ValueError("Unknown desktop operation")
        job.require_active()
        engine, hwnd = self.select(job, arguments.get("window"))
        job.require_active()
        bounds = native.client_bounds(hwnd)

        def send(action, **values):
            job.require_target(self.desktops, hwnd)
            return engine.tool("routing_input", {"action": action, "user": 0, **values})

        def move(x, y):
            x, y = validate_point(x, y, bounds)
            return send("move_to", x=bounds["x"] + x, y=bounds["y"] + y)

        if operation == "type":
            text = arguments.get("text")
            if not isinstance(text, str) or len(text) > 16384:
                raise ValueError("text must be a string of at most 16384 characters")
            send("text", text=text)
        elif operation == "key":
            keys = arguments.get("keys")
            if not isinstance(keys, list) or not (1 <= len(keys) <= 8) or not all(isinstance(key, str) for key in keys):
                raise ValueError("keys must be a list of 1–8 key names")
            held = []
            try:
                for key in keys:
                    send("key", key=key, pressed=True)
                    held.append(key)
            finally:
                for key in reversed(held):
                    send("key", key=key, pressed=False)
        elif operation == "scroll":
            delta = arguments.get("delta")
            if type(delta) is not int or not -32768 <= delta <= 32767:
                raise ValueError("delta must be a signed 16-bit wheel value")
            send("wheel", delta=delta, axis=arguments.get("axis", "vertical"))
        elif operation in ("click", "move"):
            move(arguments.get("x"), arguments.get("y"))
            if operation == "click":
                button = arguments.get("button", "primary")
                if button not in ("primary", "secondary", "middle"):
                    raise ValueError("Unknown mouse button")
                send("button", button=button, pressed=True)
                try:
                    time.sleep(0.02)
                finally:
                    send("button", button=button, pressed=False)
        elif operation == "drag":
            start = validate_point(arguments.get("x"), arguments.get("y"), bounds)
            end = validate_point(arguments.get("end_x"), arguments.get("end_y"), bounds)
            move(*start)
            send("button", button="primary", pressed=True)
            try:
                for step in range(1, 21):
                    move(round(start[0] + (end[0] - start[0]) * step / 20),
                         round(start[1] + (end[1] - start[1]) * step / 20))
                    time.sleep(0.015)
            finally:
                send("button", button="primary", pressed=False)
        job.error = None
        self.save()
        return {"job": job.metadata(), "window": hwnd, "input": "virtual", "verify": "Observe the application to confirm its result"}

    def close(self):
        failures = []
        for job in list(self.jobs.values()):
            with job.lock:
                try:
                    if job.engine is not None:
                        job.engine.close()
                except Exception as error:
                    job.error = str(error)
                    failures.append(error)
                finally:
                    job.engine = None
                    # Preserve preventive supervision across a broker restart.
                    for tree in job.process_trees:tree.disconnect()
                    for guard in job.launch_guards.values():
                        guard.close()
                    job.launch_guards.clear()
                    job.state = "paused"
                    if job.indicator:
                        job.indicator.close()
        self.save()
        if failures:
            raise ExceptionGroup("Some input workers failed during shutdown; all jobs were paused", failures)
