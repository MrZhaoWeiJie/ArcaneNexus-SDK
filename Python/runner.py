"""ArcaneNexus Python v1 worker. Launched by the host with -I -u -B."""
import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from queue import Queue
from threading import Event, Lock
import os
from pathlib import Path
import runpy
import sys

# Isolated mode deliberately omits the script directory. Load the host SDK
# before exposing the plugin's sibling modules to the Python import machinery.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from arcane import Plugin, PluginError, Task
from arcane.objects import packet, payload, serve_object
from arcane.environment import preflight
from arcane.tasks import TaskGroup, encode, error_text


from arcane.objects import _object_stop


class Calls:
    """One reader per pipe. Only the worker executing a nested call waits for its reply."""

    def __init__(self, tasks):
        self.tasks = tasks
        self.methods = ThreadPoolExecutor(max_workers=1, thread_name_prefix="arcane-method")
        self.objects = ThreadPoolExecutor(max_workers=1, thread_name_prefix="arcane-object")
        self.lock = Lock()
        self.routes = {}
        self.closed = False

    def method(self, plugin, request):
        try:
            reply = plugin._invoke(request, self.tasks)
            frame = encode(dict(reply, ok=True, rid=request["rid"]))
        except BaseException as exc:
            frame = encode(dict(error=error_text(exc), ok=False, rid=request["rid"]))
        self.tasks.send(frame)

    def nested(self, rid, mail, body, blob, **route):
        self.tasks.send_packet(packet({"invoke": body, "rid": rid, **route}, blob))
        reply = mail.get()
        if reply is None:
            raise PluginError("对象连接已关闭")
        answer, output = reply
        if not answer["ok"]:
            raise PluginError(answer["error"])
        return answer["result"], output

    def resource(self, rid, task, request):
        # Only this callback owns the rid while the tool is running. Tool
        # requests have no access to the general object-dispatch operation.
        mail = Queue()
        with self.lock:
            if rid in self.routes or self.closed:
                raise PluginError("resource_service_unavailable")
            self.routes[rid] = (mail, task._stop)
            task._resource_mail = mail
        try:
            task.check_cancelled()
            result, _ = self.nested(rid, mail, {"service": "arcane.resources/1", "request": request},
                                    b"", channel=task._channel, task=task.id)
            return result
        finally:
            with self.lock:
                task._resource_mail = None
                self.routes.pop(rid, None)
            task.check_cancelled()

    def dispatch(self, plugin, request, data):
        rid = request["rid"]
        mail = Queue()
        stop = Event()
        with self.lock:
            if rid in self.routes or self.closed:
                raise PluginError("对象调用编号无效")
            self.routes[rid] = (mail, stop)

        def nested(body, blob):
            if stop.is_set():
                raise PluginError("object_call_cancelled")
            return self.nested(rid, mail, body, blob)

        def invoke():
            token = _object_stop.set(stop)
            try:
                if stop.is_set():
                    raise PluginError("object_call_cancelled")
                result, output = plugin._objects.invoke(request["request"], data, nested)
                frame = packet(dict(ok=True, result=result, rid=rid), output)
            except BaseException as exc:
                frame = packet(dict(ok=False, error=error_text(exc), rid=rid), b"")
            finally:
                _object_stop.reset(token)
                with self.lock:
                    self.routes.pop(rid, None)
            self.tasks.send_packet(frame)
        try:
            self.objects.submit(invoke)
        except BaseException:
            with self.lock:
                self.routes.pop(rid, None)
            raise

    def resume(self, response, data):
        with self.lock:
            route = self.routes.get(response["rid"])
        if route is not None:
            route[0].put((response, data))

    def cancel(self, rid):
        with self.lock:
            route = self.routes.get(rid)
            if route is not None:
                route[1].set()
                route[0].put(None)

    def close(self, plugin):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            for mail, stop in self.routes.values():
                stop.set()
                mail.put(None)
        self.tasks.shutdown()
        self.objects.shutdown(wait=True, cancel_futures=True)
        self.methods.shutdown(wait=True, cancel_futures=True)
        if plugin is not None:
            plugin._disable()


def serve(entry, source, output):
    native_child = entry is None
    plugin = None
    tasks = TaskGroup(output)
    calls = Calls(tasks)
    try:
        for line in source:
            op = None
            tag = {}
            pending = None
            try:
                request = json.loads(line.decode("utf-8"))
                data = b""
                if "json_bytes" in request:
                    request, data = payload(source, request)
                if "rid" in request:
                    tag["rid"] = request["rid"]
                if request.get("op") == "cancel_object":
                    calls.cancel(request["target"])
                    tasks.send(encode(dict(ok=True, result=None, **tag)))
                    continue
                if request.get("op") == "return":
                    calls.resume(request, data)
                    continue
                if request.get("op") == "object" and plugin is not None:
                    if tag:
                        calls.dispatch(plugin, request, data)
                    else:
                        serve_object(plugin._objects, request, data, source, tasks.send_packet)
                    continue
                op = request["op"]
                if op == "enable":
                    if sys.version_info < (3, 10):
                        raise PluginError("Python 插件需要 Python 3.10 或更高版本")
                    if plugin is not None:
                        raise PluginError("当前插件已启用")
                    plugin_id = request["id"]
                    # A native child process receives its validated entry with
                    # the activation request instead of through command-line args.
                    if entry is None:
                        root = Path(request["directory"])
                        entry = root / request["module"]
                        sys.path[1:1] = [str(root), str(root / "vendor")]
                    if request.get("packages"):
                        sys.path.append(request["packages"])
                    preflight(Path(request.get("package") or entry.parent), plugin_id)
                    sys.path.insert(1, str(entry.parent))
                    # The host has already checked the package and selected this
                    # entry point. Discovery alone must never import plugin code.
                    candidate = runpy.run_path(str(entry)).get("plugin")
                    if not isinstance(candidate, Plugin):
                        raise PluginError("入口脚本须定义 plugin = Plugin()")
                    plugin = candidate
                    reply = {"result": plugin._enable(plugin_id, request.get("state"))}
                    if "protocol" in request:
                        reply.update(protocol=1, id=plugin_id, pid=os.getpid())
                    if "objects" in reply["result"] or "protocol" in request:
                        tasks.send_packet(packet(dict(reply, ok=True, **(tag if native_child else {})), b""))
                        continue
                elif op == "language" and plugin is not None:
                    plugin._set_language(request["state"])
                    reply = {"result": None}
                elif op == "disable":
                    previous, plugin = plugin, None
                    calls.close(previous)
                    reply = {"result": None}
                elif op in ("command", "call", "start", "tool", "setting") and plugin is not None:
                    if tag and op in ("call", "command", "setting"):
                        calls.methods.submit(calls.method, plugin, request)
                        continue
                    reply = plugin._invoke(request, tasks)
                    if isinstance(reply, Task):
                        pending = reply
                        if op == "tool" and tag and request.get("resource_service") == "arcane.resources/1":
                            pending._resources = partial(calls.resource, request["rid"])
                        reply = {"result": {"id": pending.id}}
                elif op == "cancel" and plugin is not None:
                    tasks.cancel(request["channel"], request["task"])
                    reply = {"result": None}
                elif op == "close" and plugin is not None:
                    tasks.close(request["channel"])
                    reply = {"result": None}
                else:
                    raise PluginError("插件未启用或请求类型无效")
                frame = encode(dict(reply, ok=True, **tag))
            except (Exception, SystemExit) as error:
                frame = encode({"ok": False, "error": error_text(error), **tag})
            tasks.send(frame)
            if pending is not None:
                pending._ready.set()
            if op == "disable":
                break
    finally:
        calls.close(plugin)


if __name__ == "__main__":
    # Isolate both Python print() and writes to fd 1 from the protocol pipe.
    # Ordinary input() in a handler must not consume the next host request.
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as output:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        sys.stdout = sys.stderr
        source = sys.stdin.buffer
        sys.stdin = open(os.devnull, "r")
        serve(Path(sys.argv[1]), source, output)
