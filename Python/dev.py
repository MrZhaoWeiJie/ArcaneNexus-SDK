"""Create and package an ArcaneNexus Python plugin without importing its code."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arcane import PluginError
from arcane.web import _component, _IMAGES

_MAIN = '''from pathlib import Path
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("home", "@NAME@", Path(__file__).parent / "Web/index.html")


@plugin.command("show", "打开 @NAME@", slot="menu")
def show(context: anx.Context, args: dict):
    return anx.OpenView("home")


@plugin.method("hello")
def hello(context: anx.Context, args: dict):
    name = context.project["name"] if context.project else "ArcaneNexus"
    return {"message": f"你好，{name}！"}
'''

_HTML = '''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>@NAME@</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main>
    <h1>@NAME@</h1>
    <p id="message" role="status">正在读取当前工作区…</p>
    <button id="refresh">重新读取</button>
  </main>
  <script src="main.js"></script>
</body>
</html>
'''

_CSS = ''':root { color-scheme: light dark; font: 15px/1.6 system-ui }
body { margin: 0 }
main { max-width: 42rem; margin: 8vh auto; padding: 0 2rem; overflow-wrap: anywhere }
h1 { font-size: 1.6rem }
button { font: inherit; padding: .35rem 1rem; border: 1px solid; border-radius: .5rem }
'''

_JS = '''const message = document.getElementById("message")
const refresh = document.getElementById("refresh")

async function readWorkspace() {
  refresh.disabled = true
  try {
    const reply = await arcane.invoke("hello", {})
    message.textContent = reply.message
  } catch (error) {
    message.textContent = error.message || "读取失败，请重试"
  } finally {
    refresh.disabled = false
  }
}

refresh.addEventListener("click", readWorkspace)
readWorkspace()
'''

_WEB = {".html", ".htm", ".css", ".js", *_IMAGES}
_PRIVATE = re.compile(r"(?:^|[._-])(?:secrets?|credentials?|passwords?|tokens?|keys?|private|"
                      r"api[_-]?key|id_rsa|id_ed25519|dotenv|env|venv)(?:[._-]|$)", re.I)
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.-]+")


def _plugin_id(value: str) -> None:
    if not _IDENTIFIER.fullmatch(value) or ".." in value:
        raise PluginError("插件 ID 请使用 英文字母、数字、点、下划线或连字符，不能包含连续点")
    _component(value)


def _direct(path: Path) -> os.stat_result:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise PluginError(f"路径不能经过链接或重解析点 {path.name}")
    return info


def _directory(path: Path, *, create=False) -> Path:
    path = path.absolute()
    current = Path(path.anchor)
    for name in path.parts[1:]:
        if name == "..":  # Caller-selected CLI paths only, never ZIP members.
            current = current.parent
            continue
        _component(name)
        current /= name
        try:
            info = _direct(current)
        except FileNotFoundError:
            if not create:
                raise
            current.mkdir()
            info = _direct(current)
        if not stat.S_ISDIR(info.st_mode):
            raise PluginError(f"需要目录 {name}")
    return current


def new(plugin_id: str, folder: Path) -> None:
    _plugin_id(plugin_id)
    _component(folder.name)
    target = _directory(folder.parent, create=True) / folder.name
    name = plugin_id.rsplit(".", 1)[-1]
    manifest = {"id": plugin_id, "name": name, "version": "1.0.0-alpha", "category": "工具",
                "author": "", "description": "读取当前工作区并显示问候语。",
                "usage": "启用后从标签栏「＋」或帮助菜单打开。",
                "runtime": "python", "sdkVersion": 1, "platforms": ["Windows"], "module": "main.py"}
    target.mkdir()  # Exclusive even for an existing empty directory.
    (target / "Web").mkdir()
    for filename, text in (("main.py", _MAIN), ("Web/index.html", _HTML),
                           ("Web/style.css", _CSS), ("Web/main.js", _JS),
                           ("plugin.arcanenexus", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")):
        with (target / filename).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text.replace("@NAME@", name))
    print(target / "plugin.arcanenexus")


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise PluginError("plugin.arcanenexus 不允许重复字段")
    return result


def _invalid_number(value):
    raise PluginError("plugin.arcanenexus 不允许非有限数字")


def _language_files(spec: dict) -> list[str]:
    if (not isinstance(spec, dict) or set(spec) != {"default", "resources"}
            or not isinstance(spec["resources"], dict) or not isinstance(spec["default"], str)
            or spec["default"] not in spec["resources"]):
        raise PluginError("localization 需要资源映射和已声明的默认语言")
    files = []
    for tag, path in spec["resources"].items():
        match = re.fullmatch(r"[a-z]{2,8}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2}|-[0-9]{3})?"
                             r"((?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*)", tag)
        if not match or not isinstance(path, str) or not path.endswith(".json"):
            raise PluginError(f"语言标签或 JSON 文件路径无效 {tag}")
        variants = match.group(1).split("-")
        if len(set(variants)) != len(variants):
            raise PluginError(f"重复的语言变体 {tag}")
        files.append(path)
    return list(dict.fromkeys(files))


def _check_catalog(data: bytes) -> None:
    rows = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique, parse_constant=_invalid_number)
    if not isinstance(rows, dict) or not rows:
        raise PluginError("语言文件需要非空键值表")
    for key, value in rows.items():
        if (not _IDENTIFIER.fullmatch(key) or key.startswith(".") or key.endswith(".") or ".." in key
                or not isinstance(value, str) or not value or "\x00" in value):
            raise PluginError(f"语言词条无效 {key}")
        value.encode("utf-8")


def _manifest(data: bytes) -> tuple[str, list[str]]:
    value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique, parse_constant=_invalid_number)
    if not isinstance(value, dict):
        raise PluginError("plugin.arcanenexus 须为 JSON 对象")
    for key in ("id", "name", "version", "module", "author", "category", "description",
                "usage", "textKey", "option", "dataDirectory"):
        text = value.get(key, "")
        if (not isinstance(text, str) or "\x00" in text
                or key in {"id", "name", "version", "module"} and not text.strip()
                or key in {"author", "category"} and re.search(r"[\x00-\x1f\x7f]", text)):
            raise PluginError(f"plugin.arcanenexus 字段无效 {key}")
        text.encode("utf-8")
    _plugin_id(value["id"])
    if value.get("runtime") not in ("python","javascript","native-process","native") or type(value.get("sdkVersion")) is not int or value["sdkVersion"] != 1:
        raise PluginError("插件运行方式或 SDK 版本无效")
    handlers = value.get("fileHandlers", [])
    if not isinstance(handlers, list):
        raise PluginError("fileHandlers 须为列表")
    seen = set()
    for item in handlers:
        if not isinstance(item, dict):
            raise PluginError("fileHandlers 入口应为对象")
        handler = item.get("id")
        page = item.get("page")
        name = item.get("name")
        if (not isinstance(handler, str) or not _IDENTIFIER.fullmatch(handler) or handler in seen
                or not isinstance(name, str) or not name.strip() or re.search(r"[\x00-\x1f\x7f]", name)
                or not isinstance(page, str) or not _IDENTIFIER.fullmatch(page)
                or not page.startswith(value["id"] + ".") or page.endswith(".") or ".." in page):
            raise PluginError("fileHandlers 入口 ID、名称或页面无效")
        seen.add(handler)
        extensions = item.get("extensions")
        if (not isinstance(extensions, list) or not extensions or any(
                not isinstance(ext, str) or not re.fullmatch(r'\.[^./\\:*?"<>|\x00-\x1f]+', ext) for ext in extensions)):
            raise PluginError("fileHandlers.extensions 应为带点的后缀列表")
        sources = item.get("sources", ["project"])
        if not isinstance(sources, list) or not sources or any(
                source not in ("project", "attachment", "asset") for source in sources):
            raise PluginError("fileHandlers.sources 文件来源无效")
    requirements = value.get("pythonRequirements", [])
    if not isinstance(requirements, list) or any(not isinstance(s, str) or not s.strip() for s in requirements):
        raise PluginError("pythonRequirements 各项应为非空依赖名或版本要求")
    if value.get("option") or value.get("dataDirectory"):
        raise PluginError("此打包器不处理独立窗口启动选项")
    platforms = value.get("platforms")
    if (not isinstance(platforms, list) or platforms and "Windows" not in platforms
            or any(not isinstance(item, str) or not _IDENTIFIER.fullmatch(item)
                   or item in {".", ".."} for item in platforms)):
        raise PluginError("platforms 应为空数组或包含 Windows 的平台列表")
    servers = value.get("languageServers", [])
    if not isinstance(servers, list):
        raise PluginError("languageServers 须为列表")
    ids = set()
    for item in servers:
        if not isinstance(item, dict) or item.get("transport", "stdio") != "stdio":
            raise PluginError("语言服务仅支持 stdio")
        for field in ("id", "command"):
            text = item.get(field)
            if not isinstance(text, str) or not _IDENTIFIER.fullmatch(text) or text in (".", ".."):
                raise PluginError(f"无效的语言服务字段 {field}")
        command = item["command"]
        if item["id"] in ids or command.startswith(".") or "." in command.removesuffix(".exe"):
            raise PluginError("语言服务 ID 重复或命令不是可执行文件名")
        ids.add(item["id"])
        for field in ("languages", "extensions", "args"):
            values = item.get(field, [])
            if not isinstance(values, list) or (not values and field != "args"):
                raise PluginError(f"无效的语言服务列表 {field}")
            for text in values:
                if not isinstance(text, str) or any(ord(c) < 32 for c in text):
                    raise PluginError(f"无效的语言服务参数 {field}")
                if field != "args" and (not _IDENTIFIER.fullmatch(text) or text in (".", "..")
                                        or text.startswith(".") != (field == "extensions")):
                    raise PluginError(f"无效的语言服务字段 {field}")
    suffixes = {"python":(".py",), "javascript":(".js",".mjs",".cjs"),
                "native":(".dll",), "native-process":(".dll",)}
    if Path(value["module"]).suffix not in suffixes[value["runtime"]]:
        raise PluginError("插件入口与运行方式不匹配")
    services = value.get("services", {})
    if not isinstance(services,dict):
        raise PluginError("services 须为对象")
    seen = set()
    for role, entries in services.items():
        if role not in {"provides","requires","optional"} or not isinstance(entries,list):
            raise PluginError("服务声明无效")
        for entry in entries:
            if not isinstance(entry,dict) or not isinstance(entry.get("id"),str) or not re.fullmatch(r"[A-Za-z0-9._-]+/[0-9]+",entry["id"]):
                raise PluginError("无效的服务契约")
            transport = entry.get("transport")
            if transport != "object" and (transport != "local" or value["runtime"] != "native"):
                raise PluginError("服务传输方式无效")
            key = (role=="provides",entry["id"],transport)
            if key in seen:
                raise PluginError("重复的服务声明")
            seen.add(key)
    locales = _language_files(value["localization"]) if "localization" in value else []
    return value["module"], locales


def _check_name(name: str) -> None:
    _component(name)
    if name.startswith(".") or name == "__pycache__" or _PRIVATE.search(name):
        raise PluginError(f"拒绝打包隐藏文件、环境目录或疑似私密文件 {name}")


def _file(path: Path) -> os.stat_result:
    info = _direct(path)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise PluginError(f"只允许未被硬链接的普通文件 {path.name}")
    return info


def _source(root: Path, relative: str) -> Path:
    path = root
    for name in relative.split("/"):
        _check_name(name)
        path /= name
        _direct(path)
    # Only the entry type is constrained by the selected runtime. Explicit
    # dependencies may also be data, a shared library or an interpreter.
    return path


def _web(folder: Path):
    for path in sorted(folder.iterdir()):
        if path.name.startswith(".") or path.name.casefold() in {"__pycache__", "node_modules", "venv"}:
            continue
        info = _direct(path)
        if stat.S_ISDIR(info.st_mode):
            _check_name(path.name)
            yield from _web(path)
        elif path.suffix.lower() in _WEB:
            _check_name(path.name)
            yield path


def _sources(root: Path, module: str, include: list[str]):
    yield _source(root, module)
    for path in include:
        yield _source(root, path)
    try:
        info = _direct(root / "Web")
    except FileNotFoundError:
        return
    if not stat.S_ISDIR(info.st_mode):
        raise PluginError("Web 必须是目录")
    yield from _web(root / "Web")


def _member(archive, name, size):
    # Keep hashes independent of local file times and the time of packaging.
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.file_size = size
    return archive.open(info, "w")


def _copy(archive, name, path, expected):
    with path.open("rb") as source, _member(archive, name, expected.st_size) as member:
        if not os.path.samestat(expected, os.fstat(source.fileno())):
            raise PluginError(f"文件在打包期间被替换 {name}")
        left = expected.st_size
        while left:
            data = source.read(min(left, 256 * 1024))
            if not data:
                raise PluginError(f"文件在打包期间被截断 {name}")
            member.write(data)
            left -= len(data)
        if source.read(1) or expected.st_mtime_ns != os.fstat(source.fileno()).st_mtime_ns:
            raise PluginError(f"文件在打包期间发生变化 {name}")


def pack(folder: Path, output: Path, include: list[str]) -> None:
    root = _directory(folder)
    _component(output.name)
    if output.suffix.lower() != ".arcplugin":
        raise PluginError("输出文件名须以 .arcplugin 结尾")
    path = root / "plugin.arcanenexus"
    info = _file(path)
    with path.open("rb") as manifest:
        if not os.path.samestat(info, os.fstat(manifest.fileno())):
            raise PluginError("清单在打包期间被替换")
        data = manifest.read()
    module, locales = _manifest(data)

    files = {}
    for member in _sources(root, module, locales + include):
        name = member.relative_to(root).as_posix()
        if name.casefold() == "plugin.arcanenexus" or name.casefold() in files:
            raise PluginError(f"包内路径重复 {name}")
        info = _file(member)
        files[name.casefold()] = (name, member, info)

    output = _directory(output.parent, create=True) / output.name
    if os.path.lexists(output):
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        pending = Path(temp) / "package.zip"
        with zipfile.ZipFile(pending, "x") as archive:
            with _member(archive, "plugin.arcanenexus", len(data)) as member:
                member.write(data)
            for item in files.values():
                _copy(archive, *item)
            # Check the exact archived bytes, even if the source changed since discovery.
            for name in locales:
                _check_catalog(archive.read(name))
        # Publish only a closed ZIP. rename is exclusive on Windows, link is
        # exclusive on POSIX. Neither replaces a racing destination.
        if os.name == "nt":
            pending.rename(output)
        else:
            os.link(pending, output)
    print(output)
    print("  plugin.arcanenexus")
    for name, _, _ in files.values():
        print(" ", name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    create = commands.add_parser("new", help="在新目录中创建可安装的 Python 插件")
    create.add_argument("id")
    create.add_argument("folder", type=Path)
    package = commands.add_parser("pack", help="验证清单并生成新的 .arcplugin")
    package.add_argument("folder", type=Path)
    package.add_argument("output", type=Path)
    package.add_argument("--include", action="append", default=[], help="额外模块文件的包内相对路径，可重复")
    args = cli.parse_args()
    try:
        if args.command == "new":
            new(args.id, args.folder)
        else:
            pack(args.folder, args.output, args.include)
    except FileExistsError:
        cli.error("目标已经存在，请指定新目录或新文件")
    except (PluginError, OSError, ValueError, RecursionError, zipfile.LargeZipFile) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
