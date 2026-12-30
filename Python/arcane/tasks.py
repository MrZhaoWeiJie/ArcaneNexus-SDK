"""One line-oriented transport shared by the request loop and task threads."""
from __future__ import annotations

import json
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from unicodedata import category
from uuid import uuid4

from .context import PluginError

def encode(reply, *, tool_result=False):
    return json.dumps(reply, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode() + b"\n"


def error_text(error):
    # The full traceback stays on stderr. Only explicitly authored plugin
    # messages may carry details back to the page.
    if isinstance(error, PluginError):
        text = str(error)
    else:
        traceback.print_exception(error)
        text = f"Python 插件执行失败（{type(error).__name__}）"
    return text.encode("utf-8", "replace").decode() or "Python 插件执行失败"


def _message(name, data):
    # Match the JavaScript SDK's exclusion of controls and line separators.
    if (not isinstance(name, str) or not name.strip()
            or any(not c.isprintable() and category(c) != "Zs" for c in name)
           ):
        raise PluginError("事件名称须为非空文本")
    return {"name": name, "data": data}


class TaskCancelled(Exception):
    """Raised at a cancellation checkpoint. Let it propagate after cleanup."""


class Task:
    """Handle owned by a single background callback until it returns.

    The worker forwards progress and messages to the originating page only.
    Cancellation is cooperative. A cancelled task must stop its own I/O.
    """

    def __init__(self, group, channel):
        self._group = group
        self._channel = channel
        self._id = uuid4().hex
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._closed = False
        self._resources = self._resource_mail = None

    def _cancel(self):
        self._stop.set()
        # A stopped host may retire the tool before replying to a nested query.
        mail = self._resource_mail
        if mail is not None:
            mail.put(None)

    @property
    def id(self) -> str:
        return self._id

    @property
    def cancelled(self) -> bool:
        return self._stop.is_set()

    def check_cancelled(self) -> None:
        """Raise TaskCancelled when the page, caller or plugin requested a stop."""
        if self.cancelled:
            raise TaskCancelled()

    def committed(self, receipt=None) -> None:
        """Record a confirmed effect before more work. Cancellation never undoes it."""
        frame = self._frame("committed", receipt)
        self._group.send(frame)

    def report(self, progress: float, message: str = "") -> None:
        """Report progress in [0, 1]. The receiver may coalesce intermediate updates."""
        self.check_cancelled()
        if type(progress) not in (float, int) or not 0 <= progress <= 1:
            raise PluginError("任务进度须为 0 到 1 之间的数值")
        if not isinstance(message, str):
            raise PluginError("进度说明须为文本")
        self._group.send(self._frame("progress", {"progress": progress, "message": message}), self)

    def emit(self, name: str, data=None) -> None:
        """Send a named JSON message including this task's ID."""
        self._group.message(self._channel, name, data, self)

    def _frame(self, event, data, *, tool_result=False):
        return encode({"event": event, "channel": self._channel, "task": self.id, "data": data},
                      tool_result=tool_result)

    def _run(self, handler, context, args, tool_context):
        # The host must have the ID before it receives even an instant result.
        self._ready.wait()
        try:
            self.check_cancelled()
            if tool_context is None:
                context._emit = self.emit
                frame = self._frame("complete", handler(context, args, self))
            else:
                frame = self._frame("complete", handler(tool_context(context, self), args), tool_result=True)
        except TaskCancelled:
            frame = self._frame("cancelled", None)
        except BaseException as error:
            frame = self._frame("error", error_text(error))
        finally:
            self._resources = None
            if tool_context is None:
                context._emit = None
        self._group.finish(self, frame)


class TaskGroup:
    """One queue per generation. State transitions never wait for the output pipe."""

    def __init__(self, output):
        self._output = output
        self._wire = threading.Lock()
        self._active = {}
        self._state = threading.Lock()
        self._pool = ThreadPoolExecutor(thread_name_prefix="arcane-task")
        self._closing = False

    def _write(self, frame):
        self._output.write(frame)
        self._output.flush()

    def send_packet(self, parts):
        # Do not interleave background events with an object's binary sidecar.
        with self._wire:
            for part in parts:
                self._output.write(part)
            self._output.flush()

    def send(self, frame, task=None, *, message=False):
        with self._wire:
            if task is not None:
                task.check_cancelled()
                if task._closed:
                    raise PluginError("任务已结束")
            self._write(frame)

    def message(self, channel, name, data, task=None):
        event = {"event": "message", "channel": channel, "data": _message(name, data)}
        if task is not None:
            event["task"] = task.id
        self.send(encode(event), task, message=True)

    def start(self, channel, handler, context, args, *, tool_context=None):
        if not isinstance(channel, str) or not channel:
            raise PluginError("后台任务需要有效的调用通道")
        task = Task(self, channel)
        with self._state:
            if self._closing:
                raise PluginError("插件正在停止")
            future = self._pool.submit(task._run, handler, context, args, tool_context)
            self._active[task.id] = (task, future)
        return task

    def finish(self, task, frame):
        # An already-completed write is not rolled back by a late stop request.
        with self._state:
            if self._active.pop(task.id, None) is None or task._closed:
                return
            task._closed = True
        self.send(frame)

    def cancel(self, channel, task_id):
        with self._state:
            pair = self._active.get(task_id)
            if not pair or pair[0]._channel != channel or pair[0]._closed:
                raise PluginError("当前页面没有此运行中任务")
            task, future = pair
            task._cancel()
            queued = future.cancel()
        if queued:
            self.finish(task, task._frame("cancelled", None))

    def close(self, channel):
        if not isinstance(channel, str) or not channel:
            raise PluginError("缺少待关闭的页面通道")
        with self._state:
            for task, future in list(self._active.values()):
                if task._channel == channel:
                    task._closed = True
                    task._cancel()
                    if future.cancel():
                        self._active.pop(task.id, None)

    def shutdown(self):
        with self._state:
            self._closing = True
            for task, _ in self._active.values():
                task._closed = True
                task._cancel()
                task._ready.set()
        self._pool.shutdown(wait=True, cancel_futures=True)
        with self._state:
            self._active.clear()
