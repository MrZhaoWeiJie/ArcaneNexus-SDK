"""Application objects shared by plugin workers and user programs.

Object metadata is read without executing properties. Host connections live for
one invocation. Only values and independent pixel buffers can outlive a run.
"""
from __future__ import annotations

import contextlib
import contextvars
from dataclasses import dataclass
import inspect
import json
import keyword
from collections import deque
import threading
import traceback
from typing import Any

from .context import PluginError


class ApplicationError(RuntimeError):
    """The provider rejected a call, or a previously bound object expired."""


@dataclass
class Frame:
    """Independent top-left image, with stride in bytes and an explicit pixel format."""
    width: int
    height: int
    pixels: bytes
    stride: int
    format: str = "RGBA8"
    origin: str = "top-left"
    color_space: str = "unknown"
    metadata: dict | None = None

    def __post_init__(self):
        self.pixels = bytes(self.pixels)
        if (self.width < 1 or self.height < 1 or self.stride < self.width
                or (self.format == "RGBA8" and self.stride < self.width * 4)
                or len(self.pixels) != self.height * self.stride):
            raise ValueError("帧的尺寸、行跨度与像素数据不匹配")

    def png(self) -> bytes:
        """Encode this frame explicitly. Raw reads do not allocate PNGs or attachments."""
        if self.format != "RGBA8" or self.origin != "top-left":
            raise ValueError("PNG 编码需要左上原点的 RGBA8 帧")
        import struct
        try:
            import zlib
        except ModuleNotFoundError:
            import sys
            if sys.platform != "wasi":
                raise
            # The small WASI distribution has no native zlib module. Submit
            # contiguous scanlines on the existing binary channel, without
            # importing the frame or allocating an asset for the conversion.
            import binascii
            def block(kind, data):
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", binascii.crc32(data, binascii.crc32(kind)))

            header = struct.pack(">IIBBBBB", self.width, self.height, 8, 6, 0, 0, 0)
            rows = b"".join(b"\0" + self.pixels[y:y+self.width*4]
                            for y in range(0, len(self.pixels), self.stride))
            _, image = app.plugins.request({"op": "wasi.deflate"}, rows)
            return b"\x89PNG\r\n\x1a\n" + block(b"IHDR", header) + block(b"IDAT", image) + block(b"IEND", b"")

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))

        # A fully opaque PNG can store RGB without changing any decoded
        # channel. Keep RGBA for transparency and non-contiguous input.
        tight = self.width * 4
        opaque = self.stride == tight and self.pixels[3::4].count(255) == self.width * self.height
        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2 if opaque else 6, 0, 0, 0)
        compressor = zlib.compressobj(4)
        image = bytearray()
        row = bytearray(1 + self.width * 3) if opaque else None
        for y in range(self.height):
            start = self.stride * y
            if opaque:
                for channel in range(3):
                    row[1 + channel::3] = self.pixels[start + channel:start + tight:4]
                image.extend(compressor.compress(row))
            else:
                image.extend(compressor.compress(b"\0" + self.pixels[start:start + tight]))
        image.extend(compressor.flush())
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", bytes(image)) + chunk(b"IEND", b"")


class Event:
    """Publish a stream of values. Each subscriber consumes its own queue."""
    def __init__(self):
        self._listeners = {}
        self._lock = threading.Lock()

    def emit(self, value=None):
        with self._lock:
            for items in self._listeners.values():
                items.append(value)

    def _subscribe(self, key):
        with self._lock:
            self._listeners[key] = deque()

    def _read(self, key):
        with self._lock:
            items = self._listeners[key]
            result = list(items)
            items.clear()
            return result

    def _close(self, key):
        with self._lock:
            self._listeners.pop(key, None)


def _public(name):
    return isinstance(name, str) and name.isidentifier() and not name.startswith("_") and not keyword.iskeyword(name)


def _type_name(t):
    return getattr(t, "__name__", str(t)) if t is not inspect.Signature.empty else "Any"


def _describe(obj):
    """Use class dictionaries and static lookup. Enumerating must not run a getter."""
    cls = type(obj)
    names = set()
    hints = {}
    for base in reversed(cls.__mro__):
        names.update(vars(base))
        hints.update(vars(base).get("__annotations__", {}))
    fields = vars(obj) if hasattr(cls, "__dict__") and getattr(cls, "__dictoffset__", 0) else {}
    names.update(fields)
    names.update(hints)
    members = {}
    for name in sorted(filter(_public, names)):
        raw = inspect.getattr_static(obj, name, None)
        info = {"kind": "property", "writable": True, "doc": ""}
        hint = hints.get(name, type(raw))
        if isinstance(raw, property):
            info.update(writable=raw.fset is not None, doc=inspect.getdoc(raw) or "")
            if raw.fget:
                hint = inspect.signature(raw.fget).return_annotation
        elif isinstance(raw, Event):
            info = {"kind": "event", "doc": inspect.getdoc(raw) or ""}
        elif isinstance(raw, (staticmethod, classmethod)) or inspect.isfunction(raw):
            static = isinstance(raw, staticmethod)
            func = raw.__func__ if isinstance(raw, (classmethod, staticmethod)) else raw
            signature = inspect.signature(func)
            if not static and name not in fields:
                signature = signature.replace(parameters=list(signature.parameters.values())[1:])
            info = {"kind": "method", "signature": str(signature), "doc": inspect.getdoc(func) or ""}
            hint = signature.return_annotation
        elif inspect.isclass(raw) or inspect.ismodule(raw):
            continue
        info["type"] = _type_name(hint)
        members[name] = info
    return {"doc": inspect.getdoc(cls) or "", "members": members}


def _pack(value, blobs, reference=None):
    if isinstance(value, Frame):
        return {"$frame": _pack(vars(value), blobs, reference)}
    if isinstance(value, (bytes, memoryview, bytearray)):
        view = memoryview(value).cast("B")
        part = {"$bytes": [len(blobs), len(view)]}
        blobs.extend(view)
        return part
    if value is None or isinstance(value, (int, bool, str, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [_pack(v, blobs, reference) for v in value]
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise TypeError("对象字典需要字符串键")
        result = {k: _pack(v, blobs, reference) for k, v in value.items()}
        # Do not interpret user dictionaries with reserved tags as references.
        return {"$map": result} if any(k.startswith("$") for k in result) else result
    if reference:
        return reference(value)
    raise TypeError("不支持的参数类型 " + type(value).__name__)


def _unpack(value, blobs, reference=None):
    if isinstance(value, list):
        return [_unpack(v, blobs, reference) for v in value]
    if not isinstance(value, dict):
        return value
    if "$bytes" in value:
        start, length = value["$bytes"]
        if start < 0 or length < 0 or start + length > len(blobs):
            raise ApplicationError("缓冲区引用越界")
        return bytes(blobs[start:start + length])
    if "$frame" in value:
        return Frame(**_unpack(value["$frame"], blobs, reference))
    if "$object" in value and reference:
        return reference(value)
    return {k: _unpack(v, blobs, reference) for k, v in value.get("$map", value).items()}


class _Exports:
    """Provider state for one script. Object IDs never alias a replacement."""
    def __init__(self, roots, types):
        self.refs = dict(roots)
        self.types = dict(types)
        self.subscriptions = {}
        self._serial = 0

    def _next(self):
        self._serial += 1
        return "#" + str(self._serial)

    def _reference(self, obj):
        key = next((k for k, v in self.refs.items() if obj is v), None)
        if key is None:
            key = self._next()
            self.refs[key] = obj
        name = type(obj).__name__
        info = self.types.setdefault(name, _describe(obj))
        return {"$object": key, "type": name, "description": info}

    def close(self):
        for key, event in self.subscriptions.items():
            event._close(key)
        self.subscriptions.clear()
        self.refs.clear()

    def call(self, request, data):
        op = request["op"]
        key = request["object"]
        if op == "poll":
            value = self.subscriptions[key]._read(key)
        elif op == "unsubscribe":
            self.subscriptions.pop(key)._close(key)
            value = None
        else:
            obj = self.refs[key]
            name = request["member"]
            info = self.types[type(obj).__name__]["members"].get(name)
            if not info:
                raise AttributeError(name)
            args, kwargs = _unpack([request.get("args", []), request.get("kwargs", {})],
                                   data, lambda v: self.refs[v["$object"]])
            if op == "call" and info["kind"] == "method":
                value = getattr(obj, name)(*args, **kwargs)
            elif op == "get" and info["kind"] == "property":
                value = getattr(obj, name)
            elif op == "set" and info.get("writable"):
                setattr(obj, name, args[0])
                value = None
            elif op == "subscribe" and info["kind"] == "event":
                value = self._next()
                event = getattr(obj, name)
                event._subscribe(value)
                self.subscriptions[value] = event
            else:
                raise AttributeError("该公开成员不支持此操作 " + name)
        out = bytearray()
        return _pack(value, out, self._reference), out


class Publications:
    def __init__(self):
        self._roots = {}
        self._versions = {}
        self._runs = {}
        self._types = {}

    def publish(self, name, obj, version):
        if not _public(name) or name in self._roots:
            raise PluginError("公开对象名须为唯一的公共 Python 标识符")
        if type(version) is not int or version < 1:
            raise PluginError("对象接口主版本须为正整数")
        info = _describe(obj)
        t = type(obj).__name__
        if not info["members"] or (t in self._types and self._types[t] != info):
            raise PluginError("公开对象需要非空、无冲突的类型定义")
        self._roots[name] = obj
        self._versions[name] = version
        self._types[t] = info

    def describe(self):
        if self._roots:
            return {"roots": {name: {"version": self._versions[name], "type": type(value).__name__}
                              for name, value in self._roots.items()}, "types": self._types}

    def invoke(self, request, data, transport):
        run = request["run"]
        if request["op"] == "finish":
            scope = self._runs.pop(run, None)
            if scope:
                scope.close()
            return None, b""
        if run not in self._runs:
            self._runs[run] = _Exports(self._roots, self._types)
        with bind(transport):
            return self._runs[run].call(request, data)

    def close(self):
        for scope in self._runs.values():
            scope.close()
        self._runs.clear()

def _read(source, count):
    buf = bytearray()
    while len(buf) < count:
        block = source.read(count - len(buf))
        if not block:
            raise EOFError("应用连接已关闭")
        buf.extend(block)
    return buf


def read_packet(source):
    line = source.readline()
    if not line or not line.endswith(b"\n"):
        raise EOFError("应用连接无效")
    return payload(source, json.loads(line))


def payload(source, envelope):
    """Only decimal byte counts travel on the control line."""
    return json.loads(_read(source, envelope["json_bytes"])), _read(source, envelope["binary"])


def packet(header, data):
    doc = json.dumps(header, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    sizes = json.dumps({"json_bytes": len(doc), "binary": len(data)}).encode() + b"\n"
    return sizes, doc, data


def pipe_transport(source, send):
    """Single outstanding RPC. While a plugin answers, it may call another provider."""
    def exchange(request, data):
        send(packet({"invoke": request}, data))
        response, blob = read_packet(source)
        if not response["ok"]:
            raise ApplicationError(response["error"])
        return response["result"], blob
    return exchange


def serve_object(publications, request, data, source, send):
    try:
        value, output = publications.invoke(request["request"], data, pipe_transport(source, send))
        response = packet({"result": value, "ok": True}, output)
    except (Exception, SystemExit):
        response = packet({"error": traceback.format_exc(), "ok": False}, b"")
    send(response)


class _Subscription:
    def __init__(self, obj, name):
        self._owner = obj
        self._id = obj._rpc("subscribe", name)

    def poll(self) -> list:
        """Consume pending events, in order, without blocking."""
        if not self._id:
            raise ApplicationError("订阅已关闭")
        return self._owner._rpc("poll", "", object_id=self._id)

    def close(self):
        if self._id:
            self._owner._rpc("unsubscribe", "", object_id=self._id)
            self._id = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class _EventHandle:
    def __init__(self, owner, name):
        self._owner, self._name = owner, name

    def subscribe(self):
        return _Subscription(self._owner, self._name)


def _method(name, info):
    def call(self, *args, **kwargs):
        return self._rpc("call", name, args, kwargs)
    call.__name__ = name
    call.__doc__ = name + info.get("signature", "(...)") + "\n" + info.get("doc", "")
    return call


def _member(name, info):
    if info["kind"] == "method":
        return _method(name, info)
    if info["kind"] == "event":
        return property(lambda self: _EventHandle(self, name), doc=info.get("doc"))
    setter = (lambda self, v: self._rpc("set", name, [v])) if info.get("writable") else None
    return property(lambda self: self._rpc("get", name), setter, doc=info.get("doc"))


class _Object:
    __slots__ = ("_provider", "_key")

    def __init__(self, provider, key):
        self._provider = provider
        self._key = key

    def _rpc(self, op, member, args=(), kwargs=None, object_id=None):
        return self._provider._invoke(op, object_id or self._key, member, args, kwargs or {})

    def __enter__(self):
        if not hasattr(type(self), "close"):
            raise TypeError("仅有 close() 的对象可作为上下文管理器")
        return self

    def __exit__(self, *_):
        self.close()


class _Provider:
    def __init__(self, connection, name):
        self._connection = connection
        self._name = name
        self._info, _ = connection.request({"op": "describe", "plugin": name})
        self._types = {}

    def _proxy(self, spec):
        name = spec["type"]
        if name not in self._types:
            info = spec.get("description") or self._info["types"][name]
            members = {key: _member(key, item) for key, item in info["members"].items() if _public(key)}
            self._types[name] = type(name, (_Object,), dict(members, __slots__=(), __doc__=info.get("doc")))
            self._info["types"][name] = info
        return self._types[name](self, spec["$object"])

    def _root(self, name, version=None):
        root = self._info["roots"].get(name)
        if root is None:
            raise AttributeError(self._name + "." + name)
        if version is not None and version != root["version"]:
            raise ApplicationError(f"{name} 接口主版本为 {root['version']}，请求的是 {version}")
        return self._proxy({"$object": name, "type": root["type"]})

    def __getattr__(self, name):
        if not _public(name):
            raise AttributeError(name)
        return self._root(name)

    def __dir__(self):
        return sorted(self._info["roots"])

    def _invoke(self, op, key, member, args, kwargs):
        def ref(value):
            if isinstance(value, _Object) and value._provider is self:
                return {"$object": value._key}
            raise TypeError("跨插件传递数据请使用数值、帧或原始缓冲区")

        binary = bytearray()
        rpc = {"plugin": self._name, "generation": self._info["generation"], "object": key,
               "member": member, "op": op, "args": _pack(args, binary, ref), "kwargs": _pack(kwargs, binary, ref)}
        result, raw = self._connection.request(rpc, binary)
        return _unpack(result, raw, self._proxy)


class _Connection:
    def __init__(self, transport):
        self.transport = transport
        self.active = True
        self.lock = threading.Lock()

    def request(self, request, data=b""):
        with self.lock:
            if not self.active:
                raise ApplicationError("应用连接已关闭")
            return self.transport(request, data)

    def __getitem__(self, name):
        return _Provider(self, name)

    def __iter__(self):
        return iter(self.catalog())

    def catalog(self):
        """Return installed and active object providers and their root summaries."""
        return self.request({"op": "catalog"})[0]

    def service(self, service, provider=""):
        """Resolve a manifest object service. Explicit provider wins, ambiguity is an error."""
        match, _ = self.request({"op": "resolve", "service": service, "provider": provider})
        bound = self[match["plugin"]]
        if bound._info["generation"] != match["generation"]:
            raise RuntimeError("object_provider_expired")
        return bound

    def root(self, plugin, name, version=None):
        return self[plugin]._root(name, version)

    def describe(self, plugin):
        return self[plugin]._info

    def stubs(self, plugin) -> str:
        """Generate an editable .pyi view of a provider without evaluating a property."""
        info = self.describe(plugin)
        lines = ["from __future__ import annotations", "from typing import Any", "from arcane import Frame, Event"]
        for name, definition in info["types"].items():
            if not _public(name):
                continue
            lines.append(f"\nclass {name}:")
            if not definition["members"]:
                lines.append("    ...")
            for key, entry in definition["members"].items():
                if not _public(key):
                    continue
                if entry["kind"] == "method":
                    sig = entry.get("signature", "(*args, **kwargs)")
                    sig = "(self" + ("" if sig.startswith("()") else ", ") + sig[1:]
                    lines.append(f"    def {key}{sig}: ...")
                else:
                    lines.append(f"    {key}: " + ("Event" if entry["kind"] == "event" else entry.get("type", "Any")))
        for name, root in info["roots"].items():
            lines.append(f"{name}: {root['type']}")
        return "\n".join(lines) + "\n"


_current = contextvars.ContextVar("arcane_connection", default=None)


@contextlib.contextmanager
def bind(transport):
    connection = _Connection(transport)
    token = _current.set(connection)
    try:
        yield connection
    finally:
        connection.active = False
        _current.reset(token)


_object_stop = contextvars.ContextVar("arcane_object_stop", default=None)


class _App:
    @property
    def cancelled(self):
        """Poll cancellation in a long-running published object method."""
        stop = _object_stop.get()
        return stop is not None and stop.is_set()

    @property
    def project(self):
        """Read project data, publish artifacts and report progress."""
        return self.plugins["arcane.project"].project

    def report(self, text: str):
        """Publish a visible status update without sending intermediate output to the model."""
        self.project.report(str(text))

    def publish(self, name: str, data, *, show=False):
        """Save selected bytes or a frame as an attachment. Set show to request model input."""
        return self.project.publish(name, data.png() if isinstance(data, Frame) else data, show)

    @property
    def plugins(self):
        """Discover or address published objects in the current host."""
        connection = _current.get()
        if connection is None:
            raise ApplicationError("请从 ArcaneNexus 工作台或插件调用中运行")
        return connection


app = _App()
