"""ArcaneNexus Python SDK v1. Use import arcane as anx in the entry script."""
from __future__ import annotations

from dataclasses import dataclass
import inspect
from pathlib import Path
import re
from threading import get_ident
from types import MappingProxyType
from typing import Callable, Literal, Mapping, Sequence, TypedDict, TypeVar

from .context import Context, PluginError, PluginInfo, _path
from .tasks import Task, TaskCancelled
from .objects import ApplicationError, Event, Frame, Publications, app
from .environment import check_requirements
from .web import load_web_document

__all__ = ["Context", "OpenView", "Plugin", "PluginError", "PluginInfo", "Task", "TaskCancelled", "ToolContext",
           "ApplicationError", "Event", "Frame", "Language", "Resources", "ResourcePath", "ResourceWrite",
           "ResourceTransfer", "ResourceRemove", "ResourceExport", "app", "check_requirements"]


@dataclass(frozen=True)
class Language:
    """One immutable, plugin-scoped snapshot. language is the host UI tag,
    locale is the selected resource tag (empty if none), and supported lists
    the package's declarations. strings already includes host-resolved fallback.
    """
    language: str
    locale: str
    supported: tuple[str, ...]
    strings: Mapping[str, str]

    def text(self, key: str, fallback: str | None = None) -> str:
        """Return the localized value, caller's fallback or stable key."""
        return self.strings.get(key, key if fallback is None else fallback)

    @classmethod
    def _from_host(cls, state: dict) -> Language:
        language, locale = state["language"], state["locale"]
        supported, strings = state["supported"], state["strings"]
        if (not isinstance(language, str) or not language or not isinstance(locale, str)
                or not isinstance(supported, list) or not all(isinstance(tag, str) for tag in supported)
                or (locale not in supported if supported else locale != "")
                or not isinstance(strings, dict) or not all(isinstance(value, str) for value in strings.values())):
            raise PluginError("invalid_plugin_language")
        return cls(language, locale, tuple(supported), MappingProxyType(dict(strings)))


class ResourcePath(TypedDict):
    path: str


class _WriteData(ResourcePath):
    data: str


class ResourceWrite(_WriteData, total=False):
    encoding: Literal["utf8", "base64"]
    expectedVersion: str


class ResourceTransfer(TypedDict):
    source: str
    destination: str


class ResourceRemove(ResourcePath):
    expectedVersion: str


class ResourceExport(ResourcePath):
    id: str


_Item = TypeVar("_Item")
_Batch = _Item | Sequence[_Item]


class Resources:
    """Project queries through the invoking Agent's grant, only in that tool callback.

    A single relative path or a sequence returns the same ordered items envelope.
    Check each item's ok flag. A batch can partly succeed. For indexed pages use next as offset with the
    same revision. An indexing or stale snapshot cannot prove absence.
    """

    def __init__(self, task: Task):
        self._task = task
        self._thread = get_ident()

    def _query(self, op, **args):
        task = self._task
        task.check_cancelled()
        if self._thread != get_ident() or task._closed or task._resources is None:
            raise PluginError("resource_service_unavailable")
        return task._resources(task, dict(op=op, **args))

    @staticmethod
    def _paths(paths):
        return [paths] if isinstance(paths, str) else list(paths)

    def stat(self, paths):
        return self._query("stat", paths=self._paths(paths))

    def exists(self, paths):
        return self._query("exists", paths=self._paths(paths))

    def read(self, paths, *, encoding="utf8"):
        return self._query("read", paths=self._paths(paths), encoding=encoding)

    def list(self, root=".", **options):
        return self._query("list", root=root, **options)

    def search(self, root=".", **options):
        return self._query("search", root=root, **options)

    def search_text(self, keyword: str, *, root: str = ".", limit: int | None = None):
        """Search literal text. Inspect matches and complete in the response."""
        options = {} if limit is None else {"limit": limit}
        return self._query("searchText", root=root, keyword=keyword, **options)

    def _apply(self, op, items):
        values = [items] if isinstance(items, (str, dict)) else list(items)
        if op in ("createDirectory", "importAttachment"):
            values = [{"path": item} if isinstance(item, str) else item for item in values]
        return self._query(op, items=values)

    def write(self, items: _Batch[ResourceWrite]):
        """Omit expectedVersion to create. Use the read version to replace."""
        return self._apply("write", items)

    def create_directory(self, items: _Batch[str | ResourcePath]):
        return self._apply("createDirectory", items)

    def copy(self, items: _Batch[ResourceTransfer]):
        return self._apply("copy", items)

    def move(self, items: _Batch[ResourceTransfer]):
        return self._apply("move", items)

    def remove(self, items: _Batch[ResourceRemove]):
        """Remove versioned files or empty directories. Obtain directory versions from stat."""
        return self._apply("remove", items)

    def import_attachment(self, items: _Batch[str | ResourcePath]):
        return self._apply("importAttachment", items)

    def export_attachment(self, items: _Batch[ResourceExport]):
        """Save an attachment imported during this invocation to a new project path."""
        return self._apply("exportAttachment", items)


class ToolContext:
    """One Agent invocation, bound to the caller's scope and session.

    Available only during the synchronous callback on its worker thread.
    Cancellation is cooperative. Check between units of work and bound I/O
    timeouts. Only the calling scope and this plugin's paths are supplied.
    No active tab, Web view, or window-bound system snapshots are required.
    """

    def __init__(self, payload: dict, task: Task):
        self.plugin_id = payload["plugin_id"]
        self.scope = payload["scope"]
        self.session_id = payload["owner_session"]
        self.call_id = payload["call_id"]
        self.project_path = _path(payload["project_path"])
        self.plugin_path = _path(payload["plugin_path"])
        self.package_path = _path(payload["package_path"])
        self._task = task
        self.resources = Resources(task)

    def get_project_path(self) -> Path:
        """Return the calling project's root or fail in global scope."""
        if self.project_path is None:
            raise PluginError("请先打开项目")
        return self.project_path

    def get_plugin_path(self) -> Path:
        """Return this plugin's project data directory or fail in global scope."""
        if self.plugin_path is None:
            raise PluginError("当前作用域没有插件项目目录")
        return self.plugin_path

    def get_package_path(self) -> Path:
        """Return this plugin's installed code directory."""
        return self.package_path

    @property
    def cancelled(self) -> bool:
        return self._task.cancelled

    def check_cancelled(self) -> None:
        """Raise TaskCancelled when the caller or plugin requests a stop."""
        self._task.check_cancelled()

    def report(self, progress: float, message: str = "") -> None:
        """Publish a fraction in [0, 1] and an optional non-sensitive status."""
        self._task.report(progress, message)

    def committed(self, receipt=None) -> None:
        """Report a confirmed side effect separately from the final result."""
        self._task.committed(receipt)


@dataclass(frozen=True)
class OpenView:
    """Return this from a command to open a view declared by this plugin."""

    view: str


def _name(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+(?:[.][A-Za-z0-9_-]+)*", value):
        raise PluginError("插件本地名称应由字母、数字、连字符、下划线和分段点组成")
    return value


def _handler(function: Callable, arity: int) -> None:
    if (not callable(function) or inspect.iscoroutinefunction(function)
            or inspect.isgeneratorfunction(function) or inspect.isasyncgenfunction(function)):
        raise PluginError("插件回调须为同步函数")
    try:
        inspect.signature(function).bind(*([None] * arity))
    except (TypeError, ValueError):
        raise PluginError(f"插件回调须可接收 {arity} 个位置参数") from None


def _encode_int64(value):
    if type(value) is not int or not -(1 << 63) <= value < (1 << 63):
        raise PluginError("需要 int64 整数")
    return str(value)


def _decode_int64(value):
    if not isinstance(value, str) or not re.fullmatch(r"-?[0-9]+", value):
        raise PluginError("int64 需要十进制字符串")
    return int(_encode_int64(int(value)))


class Plugin:
    """Expose one module-level 'plugin' in the entry script.

    Declare contributions during import. View and command names are local; the
    SDK prepends the installation ID. Methods are private to this worker.
    Ordinary callbacks run serially on its method queue. Tasks and tools may run in
    parallel. Synchronize shared mutable state and do not cache Context.
    """

    def __init__(self):
        self._views = {}
        self._commands = {}
        self._methods = {}
        self._tasks = {}
        self._tools = {}
        self._settings = None
        self._integers = set()
        self._objects = Publications()
        self._cleanup = None
        self._language = None
        self._language_changed = None
        self._id = None

    def _declaring(self):
        if self._id is not None:
            raise PluginError("启用后不能追加插件声明")

    def _contribution(self, name, label, project_only):
        self._declaring()
        if _name(name) in self._views or name in self._commands:
            raise PluginError("视图或命令的本地名称已登记")
        if not isinstance(label, str) or not label.strip() or not isinstance(project_only, bool):
            raise PluginError("插件需要非空显示名称和布尔值 project_only")
        return {"label": label, "projectOnly": project_only}

    def view(self, name: str, label: str, html: str, *, project_only: bool = False,
             queries=(), events=(), launch: dict | None = None) -> None:
        """Declare a local, self-contained HTML view for the new-tab menu."""
        info = self._contribution(name, label, project_only)
        if not isinstance(html, str) or not html.strip():
            raise PluginError("视图需要非空的 HTML")
        for key, values in (("queries", queries), ("events", events)):
            if isinstance(values, str):
                raise PluginError("查询和事件须使用名称列表")
            info[key] = [_name(value) for value in values]
        if launch is not None:
            if not isinstance(launch, dict) or launch.get("path", "none") not in ("none", "optional", "required"):
                raise PluginError("页面 launch 应为启动说明，path 须为 none、optional 或 required")
            info["launch"] = dict(launch)
        self._views[name] = dict(info, html=html)

    def view_file(self, name: str, label: str, path: str | Path, *, project_only: bool = False,
                  queries=(), events=(), launch: dict | None = None) -> None:
        """Declare a Web view from an HTML file with local static assets.

        Relative paths start in the installed package directory. Packaging
        happens at enable time. A rejected asset aborts activation.
        """
        self.view(name, label, load_web_document(Path(path)), project_only=project_only,
                  queries=queries, events=events, launch=launch)

    def command(self, name: str, label: str, *, slot: str = "menu", project_only: bool = False):
        """Decorate a (context, args) handler returning OpenView or a JSON value."""
        if slot not in ("menu", "navigation", "project", "composer"):
            raise PluginError("无法识别命令挂载位置")

        def register(function):
            _handler(function, 2)
            info = self._contribution(name, label, project_only)
            self._commands[name] = (dict(info, slot=slot), function)
            return function
        return register

    def shortcut(self, view: str, name: str, label: str, *, key: str = "",
                 mode: str = "", category: str = "page", category_label: str = "",
                 description: str = "") -> None:
        """Declare a page action during import, after view()/view_file().

        key uses Ctrl+Alt+Shift+F8 notation. Empty key leaves it unbound.
        Handle the local name with arcane.view.onShortcut in the focused page.
        A mode-specific action takes precedence over its page-wide fallback.
        """
        self._declaring()
        if _name(view) not in self._views:
            raise PluginError("快捷键需要已登记的视图")
        _name(name)
        _name(category)
        if mode != "":
            _name(mode)
        if not all(isinstance(v, str) for v in (label, key, category_label, description)) or not label.strip():
            raise PluginError("快捷键需要名称和有效的键位、类别及说明")
        if any(row["id"] == name for item in self._views.values() for row in item.get("shortcuts", ())):
            raise PluginError("快捷键命令名称已登记")
        *modifiers, base = key.split("+")
        if (len(set(modifiers)) != len(modifiers)
                or not set(modifiers).issubset({"Ctrl", "Alt", "Shift"})
                or (key and not re.fullmatch(r"Enter|F(?:[1-9]|1[012])|[A-Z0-9]", base))
                or (len(base) == 1 and not {"Ctrl", "Alt"}.intersection(modifiers))
                or (base == "0" and modifiers == ["Ctrl"])):
            raise PluginError("无效或保留的快捷键")
        row = dict(id=name, label=label, key=base, mode=mode, category=category,
                   control="Ctrl" in modifiers, shift="Shift" in modifiers,
                   alt="Alt" in modifiers, description=description)
        if category_label:
            row["categoryLabel"] = category_label
        self._views[view].setdefault("shortcuts", []).append(row)

    def publish(self, name: str, obj, *, version: int = 1) -> None:
        """Publish a business object and all its public members for this activation.

        Use a dedicated public class. Values and byte buffers are copied, other
        objects are bound to the calling script. Object calls are serialized on their own queue.
        Synchronize shared state with tasks and view methods.
        """
        self._declaring()
        self._objects.publish(name, obj, version)

    def method(self, name: str):
        """Expose one explicit (context, args) handler to this plugin's Web views."""
        return self._register(name, self._methods, 2)

    def task(self, name: str):
        """Expose a (context, args, task) callback running on a background thread.

        Return a JSON value on success. Check for cancellation between units
        of work. Arguments and context are private snapshots for this task.
        """
        return self._register(name, self._tasks, 3)

    def tool(self, name: str, *, description: str, parameters: dict | None = None,
             required: list[str] | None = None, project_only: bool = True,
             capability_query: bool = False, recommend_on_reference: bool = False, page_entries=()):
        """Register an Agent tool for this enablement, separate from Web methods.

        The host namespaces the local name, validates the flat JSON Schema
        properties and arguments, and applies session approvals before execution.
        All parameters are required by default. Return a JSON value
        from (ToolContext, args) or raise PluginError with a public explanation.
        Tools use this generation’s work queue alongside Web tasks.
        """
        def register(function):
            self._declaring()
            _handler(function, 2)
            if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                raise PluginError("工具名应以小写字母开头，仅使用小写字母、数字或下划线")
            if not isinstance(capability_query, bool) or not isinstance(recommend_on_reference, bool):
                raise PluginError("工具发现提示需要布尔值")
            if name in self._tools:
                raise PluginError("Agent 工具已登记")
            if not isinstance(description, str) or not description.strip() or not isinstance(project_only, bool):
                raise PluginError("工具需要非空说明和布尔值 project_only")
            properties = {} if parameters is None else parameters
            if not isinstance(properties, dict) or required is not None and not isinstance(required, list):
                raise PluginError("parameters 须为字典，required 须为参数名列表")
            schema = {"type": "object", "properties": properties, "additionalProperties": False,
                      "required": list(properties) if required is None else required}
            if isinstance(page_entries, str):
                raise PluginError("page_entries 应为页面入口名称列表")
            links = [_name(entry) for entry in page_entries]
            self._tools[name] = (dict(name=name, description=description, schema=schema,
                                      projectOnly=project_only, capabilityQuery=capability_query,
                                      recommendOnReference=recommend_on_reference,
                                      **({"pageEntries": links} if links else {})), function)
            return function
        return register

    def _register(self, name, handlers, arity):
        def register(function):
            self._declaring()
            _handler(function, arity)
            if _name(name) in handlers:
                raise PluginError("页面方法或任务已登记")
            handlers[name] = function
            return function
        return register

    @property
    def language(self) -> Language:
        """Read the latest snapshot. Retain one value for consistent multi-key reads."""
        if self._language is None:
            raise PluginError("plugin_language_unavailable")
        return self._language

    def on_language_changed(self, function: Callable[[Language], None]):
        """Declare a synchronous hook for startup and every host language change.

        Runs on the worker control thread. Only update local presentation state.
        Do not block or invoke a host service from this callback.
        """
        self._declaring()
        _handler(function, 1)
        if self._language_changed is not None:
            raise PluginError("语言变更回调已登记")
        self._language_changed = function
        return function

    def _set_language(self, state):
        value = Language._from_host(state)
        if self._language == value:
            return
        self._language = value
        if self._language_changed:
            self._language_changed(value)

    def on_disable(self, function):
        """Register a no-argument cleanup hook. It cannot run after a forced kill."""
        self._declaring()
        _handler(function, 0)
        if self._cleanup is not None:
            raise PluginError("停用回调已登记")
        self._cleanup = function
        return function

    def settings(self, declaration: dict, handler: Callable | None = None):
        """Declare sections, fields and optional HTML pages. The handler runs
        on the ordinary method queue and returns value and optional revision.
        """
        self._declaring()
        if self._settings is not None or not isinstance(declaration, dict):
            raise PluginError("设置声明须为对象且只登记一次")
        if declaration.get("fields") and not callable(handler):
            raise PluginError("设置字段需要读写函数")
        fields = []
        integers = set()
        for item in declaration.get("fields", ()):
            if item["type"] == "int64":
                integers.add(item["id"])
                item = dict(item, default=_encode_int64(item["default"]))
                if "choices" in item:
                    item["choices"] = [dict(c, value=_encode_int64(c["value"])) for c in item["choices"]]
            fields.append(item)
        self._integers = integers
        self._settings = (dict(declaration, fields=fields), handler)

    def _enable(self, plugin_id, language=None):
        self._declaring()
        self._id = plugin_id
        if language is not None:
            self._set_language(language)
        result = {
            "views": [dict(info, id=f"{plugin_id}.{key}") for key, info in self._views.items()],
            "commands": [dict(info, id=f"{plugin_id}.{key}") for key, (info, _) in self._commands.items()],
        }
        if self._settings:
            result["settings"] = self._settings[0]
        if self._tools:
            result["tools"] = [info for info, _ in self._tools.values()]
        if self._objects.describe():
            result["objects"] = self._objects.describe()
        return result

    def _invoke(self, request, tasks):
        payload = request["context"]
        if payload["plugin_id"] != self._id:
            raise PluginError("调用上下文与当前插件不匹配")
        method = request["method"]
        args = request.get("args", {})
        if not isinstance(method, str) or not isinstance(args, dict):
            raise PluginError("方法名须为字符串，参数须为 JSON 对象")
        if request["op"] == "tool":
            if method not in self._tools:
                raise PluginError("当前插件未登记此 Agent 工具")
            info, handler = self._tools[method]
            if info["projectOnly"] and payload["project_path"] is None:
                raise PluginError("此工具需要已打开的项目")
            return tasks.start(request.get("channel"), handler, payload, args, tool_context=ToolContext)
        context = Context(payload)
        if request["op"] == "setting":
            if not self._settings or not self._settings[1]:
                raise PluginError("当前插件未登记设置处理函数")
            integer = args["key"] in self._integers
            if integer:
                args = dict(args)
                for part in ("default", "value"):
                    if part in args:
                        args[part] = _decode_int64(args[part])
            result = self._settings[1](context, args)
            if not isinstance(result, dict) or "value" not in result:
                raise PluginError("设置处理函数须返回含 value 的对象")
            if integer:
                result = dict(result, value=_encode_int64(result["value"]))
            return {"result": result}
        if request["op"] == "command":
            prefix = self._id + "."
            if not method.startswith(prefix) or method[len(prefix):] not in self._commands:
                raise PluginError("当前插件未登记此命令")
            info, handler = self._commands[method[len(prefix):]]
            if info["projectOnly"] and context.project is None:
                raise PluginError("此命令需要已打开的项目")
        elif request["op"] == "start":
            if method not in self._tasks:
                raise PluginError("当前插件未登记此任务")
            return tasks.start(request.get("channel"), self._tasks[method], context, args)
        else:
            if method not in self._methods:
                raise PluginError("当前插件未登记此方法")
            handler = self._methods[method]
            channel = request.get("channel")
            if channel:
                context._emit = lambda name, data: tasks.message(channel, name, data)
        try:
            result = handler(context, args)
        finally:
            context._emit = None
        if isinstance(result, OpenView):
            if request["op"] != "command" or result.view not in self._views:
                raise PluginError("命令仅可打开本插件已登记的视图")
            if self._views[result.view]["projectOnly"] and context.project is None:
                raise PluginError("此视图需要已打开的项目")
            return {"result": None, "open": f"{self._id}.{result.view}"}
        return {"result": result}

    def _disable(self):
        self._language_changed = None
        try:
            self._objects.close()
            cleanup, self._cleanup = self._cleanup, None
            if cleanup:
                cleanup()
        finally:
            self._language = None
