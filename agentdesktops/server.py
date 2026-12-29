"""Local authenticated pipe broker and an MCP stdio frontend."""
import csv
import hashlib
import hmac
import io
import json
from multiprocessing.connection import Client, Listener
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

from .broker import Broker, ROOT, JobOperationError
from . import native

DATA = Path(os.environ.get('AGENTDESKTOPS_STATE_DIR') or ROOT / 'data/agentdesktops')
IDENTITY = hashlib.sha256(str(DATA.resolve()).lower().encode()).hexdigest()[:20]
ADDRESS = r"\\.\pipe\AgentDesktops-" + IDENTITY


def mailbox_directory():
    override=os.environ.get('AGENTDESKTOPS_EXCHANGE_DIR')
    if override:return Path(override)
    metadata=ROOT/'sdk/runtime.json'
    if metadata.is_file():return Path(json.loads(metadata.read_text(encoding='utf-8'))['exchangeDir'])
    return Path.home()/'Documents/Codex/.agentdesktops-exchange'/IDENTITY


@contextmanager
def startup_interlock(require_current=False):
    if not (ROOT/'release-layout.json').exists():
        yield
        return
    from .release import management_lock
    installed=DATA.parent
    with management_lock(installed):
        if not (installed/'installation.json').is_file():
            raise RuntimeError('AgentDesktops is uninstalled or not activated')
        if (installed/'state/pending-update.json').exists():
            raise RuntimeError('An interrupted update needs recovery before starting')
        active=json.loads((installed/'active.json').read_text())['version']
        if require_current and ROOT.resolve()!=(installed/'versions'/active).resolve():
            raise RuntimeError('This frontend belongs to an inactive release; use the stable launcher')
        yield


def boot_command():
    with startup_interlock():
        if (ROOT/'release-layout.json').exists():return [str(DATA.parent/'AgentDesktops.exe'),'--daemon']
        return [sys.executable,str(ROOT/'agentdesktops-mcp.py'),'--daemon']


def session_arguments(arguments, broker, secret):
    arguments = dict(arguments)
    context = arguments.pop('_session', None)
    if context is None:
        return arguments
    thread, work = context.get('threadId'), context.get('workKey')
    if not isinstance(thread, str) or not 1 <= len(thread) <= 256 or not isinstance(work, str) or not 1 <= len(work) <= 100:
        raise ValueError('A stable threadId and work_key are required')
    activity = 'chat-' + hmac.new(secret, json.dumps([thread, work]).encode(), hashlib.sha256).hexdigest()[:40]
    arguments['activity'] = activity
    with broker.store_lock:
        existing = broker.jobs.get(activity)
        if existing and not arguments.get('lease'):
            if arguments.get('operation') != 'observe':
                raise RuntimeError('This work already exists. Observe it before further actions.')
            arguments['lease'] = existing.lease
    return arguments


def key():
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "broker.key"
    try:
        with path.open("xb") as stream:
            stream.write(secrets.token_bytes(32))
        account = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], text=True,
                                          creationflags=subprocess.CREATE_NO_WINDOW)
        sid = next(csv.reader(io.StringIO(account.strip())))[1]
        subprocess.run(["icacls", str(DATA), "/inheritance:r", "/grant:r",
                        "*" + sid + ":(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"],
                       check=True, stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    except FileExistsError:
        pass
    secret = path.read_bytes()
    if len(secret) != 32:
        raise RuntimeError("Invalid broker authentication key")
    return secret


def connect():
    secret = key()
    try:
        return Client(ADDRESS, family="AF_PIPE", authkey=secret)
    except (OSError, EOFError):
        with (DATA / "broker.log").open("ab") as log:
            subprocess.Popen(boot_command(),
                             cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            return Client(ADDRESS, family="AF_PIPE", authkey=secret)
        except (OSError, EOFError):
            time.sleep(0.1)
    raise RuntimeError("The desktop broker could not start. Inspect data/agentdesktops/broker.log")


def call(arguments):
    with connect() as connection:
        connection.send_bytes(json.dumps(arguments).encode("utf-8"))
        if not connection.poll(65):
            raise TimeoutError("The broker did not complete. Inspect the job before retrying an action.")
        response = json.loads(connection.recv_bytes(32_000_000))
        if not response.get("ok"):
            if "job" in response:
                raise JobOperationError(response.get("error", "Desktop operation failed"), response["job"])
            raise RuntimeError(response.get("error", "Desktop operation failed"))
        return response["result"]


def service():
    """Per-user hidden watchdog; no desktop/window/input actions."""
    DATA.mkdir(parents=True, exist_ok=True)
    mutex = native.KERNEL.CreateMutexW(None, True, 'Local\\AgentDesktops.Service.'+IDENTITY)
    if not mutex:raise OSError('Cannot create service mutex')
    if native.C.get_last_error()==183:
        native.KERNEL.CloseHandle(mutex)
        return
    stop=DATA/'service.stop'
    try:
        with startup_interlock(require_current=True):
            stop.unlink(missing_ok=True)
            (DATA/'service.json').write_text(json.dumps({'pid':os.getpid(),'token':native.creation_token(os.getpid())}))
        while not stop.exists():
            try:
                with Client(ADDRESS,family='AF_PIPE',authkey=key()) as connection:
                    connection.send_bytes(b'{"operation":"list"}')
                    if not connection.poll(5):raise RuntimeError('The desktop broker is unresponsive')
                    connection.recv_bytes(131072)
            except (OSError, EOFError):
                with (DATA/'broker.log').open('ab') as log:
                    # The stable launcher chooses the active release after an update.
                    launcher=ROOT.parent.parent/'AgentDesktops.exe'
                    command=[str(launcher),'--daemon'] if launcher.exists() else [sys.executable,str(ROOT/'agentdesktops-mcp.py'),'--daemon']
                    subprocess.Popen(command,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,
                        stdin=subprocess.DEVNULL,stdout=log,stderr=log)
            for _ in range(10):
                if stop.exists():break
                time.sleep(.1)
    finally:
        native.KERNEL.ReleaseMutex(mutex)
        native.KERNEL.CloseHandle(mutex)


def daemon():
    mutex = native.KERNEL.CreateMutexW(None, True, "Local\\AgentDesktops-" + IDENTITY)
    if not mutex:
        raise OSError("Cannot create broker instance mutex")
    if native.C.get_last_error() == 183:
        native.KERNEL.CloseHandle(mutex)
        return
    broker = None
    listener = None
    local_api = None
    stopping = threading.Event()
    try:
        with startup_interlock(require_current=True):
            broker = Broker(data_dir=DATA)
            listener = Listener(ADDRESS, family="AF_PIPE", authkey=key())
        from .mailbox import Mailbox
        mailbox = Mailbox(mailbox_directory(), key(),
                          lambda request: rpc(request, lambda args: broker.dispatch(session_arguments(args, broker, key()))))
        mailbox.start()

        def serve(connection):
            with connection:
                try:
                    arguments = json.loads(connection.recv_bytes(131072))
                    if arguments.get("operation") == "shutdown_if_idle":
                        result = broker.stop_if_idle()
                        stopping.set()
                    elif arguments.get("operation") == "shutdown":
                        stopping.set()
                        result = {"stopping": True}
                    else:
                        result = broker.dispatch(session_arguments(arguments, broker, key()))
                    connection.send_bytes(json.dumps({"ok": True, "result": result}).encode("utf-8"))
                except Exception as error:
                    try:
                        failure = {"ok": False, "error": str(error)}
                        if isinstance(error, JobOperationError):
                            failure["job"] = error.job
                        connection.send_bytes(json.dumps(failure).encode("utf-8"))
                    except (OSError, EOFError):
                        pass

        def monitor():
            while not stopping.wait(0.3):
                try:broker.retired.collect({job.desktop for job in list(broker.jobs.values())})
                except (OSError,RuntimeError):pass  # Retry; never force-close an app or change desktop.
                for job in list(broker.jobs.values()):
                    if not job.lock.acquire(blocking=False):
                        continue
                    try:
                        if broker.jobs.get(job.activity) is not job or job.state in ("releasing", "released"):
                            continue
                        broker.refresh(job)
                    except Exception as error:
                        job.error = str(error)
                        if job.engine is not None and job.state == "running":
                            try:
                                job.engine.tool("routing_input", {"action": "pause"})
                            except Exception:
                                pass
                        job.state = "paused"
                        for guard in job.launch_guards.values():
                            guard.set_interactive(True)
                    finally:
                        job.lock.release()

        threading.Thread(target=monitor, daemon=True).start()
        while not stopping.is_set():
            connection = listener.accept()
            handler = threading.Thread(target=serve, args=(connection,))
            handler.start()
            # A local shutdown request wakes this accept loop by closing its own connection.
            handler.join(timeout=0.01)
    finally:
        stopping.set()
        if local_api is not None:
            local_api.close()
        if 'mailbox' in locals():
            mailbox.close()
        if listener is not None:
            listener.close()
        if broker is not None:
            broker.close()
        native.KERNEL.ReleaseMutex(mutex)
        native.KERNEL.CloseHandle(mutex)


TOOL = {
    "name": "agent_desktop",
    "description": "Operate Windows apps entirely in the background inside an agent-owned native Win+Tab desktop with independent virtual input. Never switch the user's current desktop or activate a personal window. Begin with launch, choose an opaque activity ID for this chat/work, and retain its returned lease for every later call. Use a distinct activity per independent job. The user alone chooses when to visit desktops, without pausing the agent. Coordinates are relative to the selected client-window screenshot. pause/resume are explicit manual takeover. release stops virtual input and preserves applications. These calls use the AgentDesktops engine; native Computer Use is a separate runtime available only after explicit user consent. Observe after actions to verify their effect. If this route fails, explain why and ask for explicit permission before using native Computer Use on the personal desktop; never switch automatically.",
    "inputSchema": {
        "type": "object", "additionalProperties": False, "required": ["operation"],
        "properties": {
            "operation": {"type": "string", "enum": ["capabilities", "list_apps", "list", "launch", "observe", "click", "move", "type", "key", "scroll", "drag", "set_value", "secondary_action", "pause", "resume", "release"]},
            "activity": {"type": "string", "maxLength": 100},
            "work_key": {"type": "string", "maxLength": 100,
                "description": "Stable work key within this Codex chat; the client supplies thread identity as MCP metadata. Use observe to reconnect."},
            "lease": {"type": "string"}, "label": {"type": "string", "minLength": 1, "maxLength": 64,
                "description": "Required for the first launch. Descriptive title of the work, used verbatim as the Win+Tab desktop name, e.g. Controllo fatture or Test del sito. Avoid generic agent numbers."},
            "executable": {"type": "string"}, "arguments": {"type": "array", "items": {"type": "string"}},
            "window": {"type": "integer"}, "capture": {"type": "boolean"},
            "include_text":{"type":"boolean","description":"Include a bounded accessibility tree with fresh element indexes."},
            "include_related":{"type":"boolean"},
            "capture_backend":{"type":"string","enum":["auto","printwindow","wgc"]},
            "observation_id":{"type":"string","description":"Reference from the latest observation. Required for element actions; stale refs are rejected."},
            "element_index":{"type":"integer","minimum":0,"maximum":255},
            "value":{"type":"string","maxLength":16384},
            "action":{"type":"string","description":"Observed accessibility action, e.g. Invoke, Toggle, Expand, Collapse or Scroll Down."},
            "click_count":{"type":"integer","minimum":1,"maximum":3},
            "modifiers":{"type":"array","maxItems":4,"items":{"type":"string"}},
            "delta_x":{"type":"integer","minimum":-32768,"maximum":32767},
            "delta_y":{"type":"integer","minimum":-32768,"maximum":32767},
            "path":{"type":"array","minItems":2,"maxItems":100,"items":{"type":"object","required":["x","y"],"additionalProperties":False,"properties":{"x":{"type":"integer"},"y":{"type":"integer"}}}},
            "x": {"type": "integer"}, "y": {"type": "integer"},
            "end_x": {"type": "integer"}, "end_y": {"type": "integer"},
            "text": {"type": "string", "maxLength": 16384},
            "keys": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 8},
            "button": {"type": "string", "enum": ["primary", "secondary", "middle"]},
            "delta": {"type": "integer", "minimum": -32768, "maximum": 32767},
            "axis": {"type": "string", "enum": ["vertical", "horizontal"]},
        },
    },
}


def result_blocks(result):
    capture = result.pop("capture", None)
    content = [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]
    if capture:
        content.extend(capture.get("content", []))
    return {"content": content, "structuredContent": result}


MCP_VERSIONS = ('2024-11-05', '2025-06-18', '2025-11-25')


def rpc(request, dispatch):
    """The same MCP methods over both supported local transports."""
    request_id = request.get('id') if isinstance(request, dict) else None
    try:
        if not isinstance(request, dict) or request.get('jsonrpc') != '2.0' or not isinstance(request.get('method'), str):
            raise ValueError('Expected JSON-RPC object')
        method = request.get('method')
        params = request.get('params', {})
        if not isinstance(params, dict):
            raise TypeError('Expected an object for params')
        if method == 'initialize':
            requested = params.get('protocolVersion', MCP_VERSIONS[0])
            result = {'protocolVersion': requested if requested in MCP_VERSIONS else MCP_VERSIONS[-1],
                      'capabilities': {'tools': {}},
                      'serverInfo': {'name': 'AgentDesktops', 'version': '0.4.1'}, 'instructions': TOOL['description']}
        elif method == 'ping':
            result = {}
        elif method == 'tools/list':
            result = {'tools': [TOOL]}
        elif method == 'tools/call':
            if params.get('name') != TOOL['name']:
                raise TypeError('Unknown tool')
            supplied = params.get('arguments', {})
            if not isinstance(supplied, dict) or supplied.keys() - TOOL['inputSchema']['properties'].keys():
                raise TypeError('Expected only documented agent_desktop arguments')
            arguments = supplied.copy()
            if 'work_key' in arguments:
                meta = params.get('_meta')
                if not isinstance(meta, dict) or not meta.get('threadId'):
                    raise TypeError('work_key requires threadId metadata. Use activity and lease with other clients.')
                arguments['_session'] = {'threadId': meta['threadId'],
                                         'workKey': arguments.pop('work_key')}
            if arguments.get('operation') not in TOOL['inputSchema']['properties']['operation']['enum']:
                raise TypeError('Unknown desktop operation')
            try:
                result = result_blocks(dispatch(arguments))
            except Exception as error:
                detail = {'error': str(error), 'fallback': {
                    'route': 'computer_use', 'requires_user_consent': True,
                    'question': 'AgentDesktops non riesce a completare questa attivit\u00e0. '
                                'Posso usare Computer Use sul desktop principale per questa attivit\u00e0? '
                                'Potrebbe muovere il mouse e la tastiera mentre lavori.'}}
                if isinstance(error, JobOperationError):
                    detail['job'] = error.job
                result = {'isError': True, 'content': [{'type': 'text', 'text': json.dumps(detail)}],
                          'structuredContent': detail}
        else:
            return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32601, 'message': 'Method not found'}}
        return {'jsonrpc': '2.0', 'id': request_id, 'result': result}
    except TypeError as error:
        return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32602, 'message': str(error)}}
    except Exception as error:
        return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32600, 'message': str(error)}}


def mcp():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", write_through=True)
    while True:
        line = sys.stdin.readline(131074)
        if not line:
            break
        try:
            if len(line)>131072:
                while not line.endswith("\n"):
                    line=sys.stdin.readline(131074)
                    if not line:break
                raise ValueError("MCP request exceeds the supported size")
            request=json.loads(line)
            if isinstance(request,dict) and 'id' not in request:continue
            response=rpc(request,call)
        except json.JSONDecodeError:
            response={'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Parse error'}}
        except Exception as error:
            response={'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':str(error)}}
        print(json.dumps(response,ensure_ascii=False),flush=True)


def main():
    if '--manage' in sys.argv:
        from .release import main as release_main
        release_main(sys.argv[sys.argv.index('--manage')+1:])
        return
    if '--service' in sys.argv:
        service()
        return
    if '--guardian' in sys.argv:
        from .guardian import main as guardian_main
        guardian_main(sys.argv[sys.argv.index('--guardian')+1])
        return
    if "--daemon" in sys.argv:
        daemon()
    elif "--status" in sys.argv:
        print(json.dumps(call({"operation": "list"}), indent=2, ensure_ascii=False))
    elif "--stop" in sys.argv:
        print(json.dumps(call({"operation": "shutdown"})))
        # Wake the listener so it can observe its shutdown flag.
        try:
            Client(ADDRESS, family="AF_PIPE", authkey=key()).close()
        except (OSError, EOFError):
            pass
    else:
        mcp()
