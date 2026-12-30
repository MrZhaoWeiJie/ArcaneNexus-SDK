"""创建 Python、TypeScript 或 C++ 插件工程，或将已有插件打包为 .arcplugin。"""
from __future__ import annotations

import argparse
from html import escape
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import uuid
import zipfile

SDK = Path(__file__).resolve().parent
sys.path.insert(0, str(SDK / "Python"))
from arcane import PluginError
from arcane.web import _component, _IMAGES

# Source and exported SDKs differ in the casing of the examples directory.
_EXAMPLES = SDK / "Examples"
if not _EXAMPLES.is_dir():
    _EXAMPLES = SDK / "examples"
_NATIVE = {"arkui": ("harmonyos", "HelloArcaneNexus/HarmonyOS"), "winui": ("windows", "HelloArcaneNexus/Windows")}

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

_TS = '''import type { Plugin } from "./worker.mjs";

const plugin: Plugin = {
  id: "@ID@",
  tools: {
    hello: {
      description: "返回 @NAME@ 插件的问候语。",
      schema: { type: "object", properties: {}, additionalProperties: false },
      run() {
        return { message: "你好，来自 @NAME@！" };
      }
    }
  }
};

export default plugin;
'''

_TSCONFIG = '''{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "strict": true,
    "noEmitOnError": true,
    "rootDir": ".",
    "outDir": "dist"
  },
  "files": ["main.mts"]
}
'''

_CPP = '''#include <ArcanePlugin.hpp>
#include <ArcaneTools.h>
#include <string_view>

namespace
{
int32_t ARCANE_PLUGIN_CALL Hello(void*, const ArcaneToolCall* call) noexcept
{
    if (!call || call->size < sizeof(*call) || !call->cancelled || !call->reply)
        return ARCANE_PLUGIN_FAILED;
    if (call->cancelled(call->context)) return ARCANE_TOOL_CANCELLED;
    return call->reply(call->context, %s);
}

class Plugin final
{
    ArcanePluginTool tool_{
        "hello", "返回 %s 插件的问候语。",
        R"({"type":"object","properties":{},"additionalProperties":false})",
        0, this, Hello
    };
    ArcanePluginTools tools_{sizeof(ArcanePluginTools), 1, &tool_};
public:
    explicit Plugin(ArcaneHostApi const&) {}
    const void* Query(std::string_view key) const noexcept
    {
        return key == ARCANE_PLUGIN_TOOLS_V1 ? &tools_ : nullptr;
    }
};
}

ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::PublishInstance<Plugin>(host, plugin, "%s");
}
'''

_CMAKE = '''cmake_minimum_required(VERSION 3.21)
project(ArcanePlugin LANGUAGES CXX)

set(supported_platforms @PLATFORMS@)
if(CMAKE_SYSTEM_NAME STREQUAL "OHOS")
    set(ARCANE_PLATFORM HarmonyOS)
elseif(WIN32)
    set(ARCANE_PLATFORM Windows)
else()
    message(FATAL_ERROR "Unsupported target system: ${CMAKE_SYSTEM_NAME}")
endif()
if(NOT ARCANE_PLATFORM IN_LIST supported_platforms)
    message(FATAL_ERROR "Target ${ARCANE_PLATFORM} is outside this project (allowed platforms: ${supported_platforms})")
endif()

# The public SDK supplies headers outside the target toolchain's sysroot.
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED NO_CMAKE_FIND_ROOT_PATH)
add_library(Plugin MODULE main.cpp)
target_compile_features(Plugin PRIVATE cxx_std_17)
target_link_libraries(Plugin PRIVATE ArcaneNexus::PluginSDK)
if(MSVC)
    target_compile_options(Plugin PRIVATE /utf-8)
endif()

set(package "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>")
set_target_properties(Plugin PROPERTIES OUTPUT_NAME "@ID@"
    RUNTIME_OUTPUT_DIRECTORY "${package}" LIBRARY_OUTPUT_DIRECTORY "${package}")
configure_file(plugin.arcanenexus.in manifest.in @ONLY)
file(GENERATE OUTPUT "${package}/plugin.arcanenexus" INPUT "${CMAKE_CURRENT_BINARY_DIR}/manifest.in")
'''

_PLATFORMS = {"windows": ["Windows"], "harmonyos": ["HarmonyOS"], "both": ["Windows", "HarmonyOS"]}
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


def _native_project(template: str, plugin_id: str, name: str) -> tuple[dict, dict[str, str]]:
    root = _EXAMPLES / _NATIVE[template][1]
    manifest = json.loads((root / "plugin.arcanenexus").read_bytes())
    old_id = manifest["id"]
    manifest.update(id=plugin_id, name=name, author="")
    for handler in manifest.get("fileHandlers", []):
        handler["page"] = plugin_id + handler["page"][len(old_id):]
    files = {"Palette.h": (root.parent / "Cpp/Palette.h").read_text(encoding="utf-8")}
    source = "Card.cpp" if template == "arkui" else "HelloWinUI.cpp"
    files[source] = (root / source).read_text(encoding="utf-8").replace("../Cpp/Palette.h", "Palette.h").replace(old_id, plugin_id)
    if template == "arkui":
        files["CMakeLists.txt"] = (root / "CMakeLists.txt").read_text(encoding="utf-8")
        return manifest, files

    text_key = manifest["textKey"]
    manifest["textKey"] = plugin_id
    project = (root / "HelloWinUI.vcxproj").read_text(encoding="utf-8")
    files["HelloWinUI.vcxproj"] = re.sub(r"<ProjectGuid>.*?</ProjectGuid>", f"<ProjectGuid>{{{uuid.uuid4()}}}</ProjectGuid>", project)
    for file in manifest["localization"]["resources"].values():
        catalog = json.loads((root / file).read_bytes())
        catalog = {key.replace(text_key, plugin_id): value
                   for key, value in catalog.items()}
        catalog[plugin_id + ".Name"] = name
        files[file] = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
    return manifest, files


def new(folder: Path, language: str, platform: str, *, name: str | None = None,
        runtime: str | None = None, template: str | None = None) -> None:
    cpp = language in ("cpp", "c++")
    if runtime and not cpp:
        raise PluginError("--runtime 仅适用于 C++ 工程")
    if template:
        target_platform, _ = _NATIVE[template]
        if not cpp or platform != target_platform or runtime == "native-process":
            raise PluginError(f"{template} 需要 --language cpp --platform {target_platform} 和进程内运行方式")
    _component(folder.name)
    name = folder.name if name is None else name.strip()
    if not name or re.search(r"[\x00-\x1f\x7f]", name):
        raise PluginError("插件名称不能为空或包含控制字符")

    # Allocate once per new project. pack preserves the manifest, including for updates.
    plugin_id = "plugin." + uuid.uuid4().hex
    platforms = _PLATFORMS[platform]
    manifest_file = "plugin.arcanenexus"
    literal = json.dumps(name, ensure_ascii=False)[1:-1]
    # Only the portable C++ template passes the manifest through configure_file(@ONLY).
    display = "@NAME@" if cpp and not template else name
    manifest = {"id": plugin_id, "name": display, "version": "1.0.0-alpha", "category": "工具",
                "author": "", "sdkVersion": 1, "platforms": platforms}
    if template:
        manifest, files = _native_project(template, plugin_id, name)
    elif language == "python":
        manifest.update(runtime="python", module="main.py", description="读取当前工作区并显示问候语。",
                        usage="启用后从标签栏「＋」或帮助菜单打开。")
        files = {"main.py": _MAIN.replace("@NAME@", literal), "Web/index.html": _HTML.replace("@NAME@", escape(name)),
                 "Web/style.css": _CSS, "Web/main.js": _JS}
    else:
        manifest.update(description=f"向 Agent 提供 {display} 的问候工具。",
                        usage=f"启用后请 Agent 调用 {display} 插件的 hello 工具。")
        if language in ("ts", "typescript"):
            manifest.update(runtime="javascript", module="dist/main.mjs")
            # The type-only import disappears during compilation. Keep projects movable.
            files = {"main.mts": _TS.replace("@ID@", plugin_id).replace("@NAME@", literal), "tsconfig.json": _TSCONFIG,
                     "worker.d.mts": (SDK / "JavaScript/worker.d.mts").read_text(encoding="utf-8")}
        else:
            # Emit one manifest per actual build target, including for a dual-platform project.
            manifest_file += ".in"
            manifest.update(runtime=runtime or "native", module="$<TARGET_FILE_NAME:Plugin>", platforms=["@ARCANE_PLATFORM@"])
            reply = json.dumps({"message": f"你好，来自 {name}！"}, ensure_ascii=False)
            files = {"main.cpp": _CPP % (json.dumps(reply, ensure_ascii=False), literal, plugin_id),
                     "CMakeLists.txt": _CMAKE.replace("@PLATFORMS@", " ".join(platforms)).replace("@ID@", plugin_id)}
    definition = json.dumps(manifest, ensure_ascii=False, indent=2)
    if manifest_file.endswith(".in"):
        # Keep the name literal through both configure_file and file(GENERATE).
        definition = definition.replace("@NAME@", literal.replace("@", r"\u0040").replace("$", r"\u0024"))
    files[manifest_file] = definition + "\n"
    target = _directory(folder.parent, create=True) / folder.name
    target.mkdir()  # Exclusive even for an existing empty directory.
    for filename, text in files.items():
        path = target / filename
        if path.parent != target:
            path.parent.mkdir(exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    print(target / manifest_file)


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
    platforms = value.get("platforms")
    if (not isinstance(platforms, list) or platforms and "Windows" not in platforms and "HarmonyOS" not in platforms
            or any(not isinstance(item, str) or not _IDENTIFIER.fullmatch(item)
                   or item in {".", ".."} for item in platforms)):
        raise PluginError("platforms 应为空数组或包含 Windows、HarmonyOS 中至少一项的平台列表")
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
    suffixes = {"python": (".py",), "javascript": (".js", ".mjs", ".cjs"),
                "native": (".dll", ".so"), "native-process": (".dll", ".so")}
    suffix = Path(value["module"]).suffix
    if suffix not in suffixes[value["runtime"]]:
        raise PluginError("插件入口与运行方式不匹配")
    if platforms and suffix in (".dll", ".so"):
        target = "Windows" if suffix == ".dll" else "HarmonyOS"
        if target not in platforms:
            raise PluginError(f"{suffix} 入口要求 platforms 包含 {target}")
    # ResolveStandalone loads the enabled Windows module in the host process.
    # Match the manifest's identifier and single directory component rules.
    option, directory = value.get("option", ""), value.get("dataDirectory", "")
    if option or directory:
        if value["runtime"] != "native" or suffix != ".dll":
            raise PluginError("独立窗口启动选项仅适用于 Windows 进程内原生插件")
        if (not option.startswith("--") or not _IDENTIFIER.fullmatch(option[2:])
                or option[2:] in (".", "..") or not directory):
            raise PluginError("独立窗口需要同时声明 option（--加标识符）和 dataDirectory（单个目录名）")
        _component(directory)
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
    cli = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""从 SDK 根目录开始
  python %(prog)s help new
  python %(prog)s help pack
  python %(prog)s new Hello --name "问候助手" --language python --platform both
  python %(prog)s pack Hello build/Hello.arcplugin""")
    commands = cli.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "new", help="按语言和目标平台创建插件工程", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="自动生成插件 ID 并写入工程。更新、换机和跨平台构建沿用同一工程和 ID。\n"
                    "语言和目标平台均为必填，取值不区分大小写。双平台脚本共用一个包，C++ 共用源码并分别构建。",
        epilog="""创建示例
  python %(prog)s Hello --name "问候助手" --language python --platform both
  python %(prog)s HelloTS --lang ts --platform windows
  python %(prog)s HelloCpp --lang cpp --platform harmonyos

Python 可直接打包。TypeScript 先运行 tsc -p HelloTS。C++ 用目标工具链构建后打包。
运行 python arcanenexusdev.py help pack 查看打包示例。""")
    create.add_argument("folder", type=Path, help="要创建的工程目录，须尚不存在")
    create.add_argument("--name", help="插件显示名称，默认使用新目录名")
    templates = [key for key, (_, sample) in _NATIVE.items() if (_EXAMPLES / sample / "plugin.arcanenexus").is_file()]
    if templates:
        create.add_argument("--template", choices=templates, help="按目标平台创建进程内 C++ 工程，winui 对应 windows，arkui 对应 harmonyos，与开发机系统无关")
    create.add_argument("--language", "--lang", required=True, type=str.lower,
                        choices=("python", "ts", "typescript", "cpp", "c++"), help="Python、TypeScript 或 C++")
    create.add_argument("--platform", required=True, type=str.lower, choices=tuple(_PLATFORMS),
                        help="目标系统 Windows、HarmonyOS 或双平台 both，不限开发机系统")
    create.add_argument("--runtime", choices=("native", "native-process"),
                        help="C++ 运行方式，默认 native，选择 native-process 在独立进程执行")
    package = commands.add_parser(
        "pack", help="验证清单并生成新的 .arcplugin", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="沿用 plugin.arcanenexus 的插件 ID，验证清单和入口文件并生成 .arcplugin。已有文件不会被覆盖。",
        epilog="""打包示例
  python %(prog)s Hello build/Hello.arcplugin
  python %(prog)s HelloTS build/HelloTS.arcplugin
  python %(prog)s build/HelloCpp/package/Release build/HelloCpp.arcplugin
  python %(prog)s examples/FileNotes build/FileNotes.arcplugin --include page.html

Python 和 TypeScript 模板从工程根目录打包。C++ 从构建产物目录打包，鸿蒙原生库按设备要求先签名。""")
    package.add_argument("folder", type=Path, help="包含 plugin.arcanenexus 和运行入口的目录，支持 Python、编译后的 JavaScript 和原生库")
    package.add_argument("output", type=Path, help="新建 .arcplugin 文件的路径")
    package.add_argument("--include", action="append", default=[], help="额外模块文件的包内相对路径，可重复")
    guide = commands.add_parser("help", help="查看全部命令或指定命令的参数和示例")
    guide.add_argument("topic", nargs="?", choices=tuple(commands.choices), help="省略时显示总览")
    args = cli.parse_args(sys.argv[1:] or ["--help"])
    if args.command == "help":
        commands.choices.get(args.topic, cli).print_help()
        return
    try:
        if args.command == "new":
            new(args.folder, args.language, args.platform, name=args.name, runtime=args.runtime,
                template=getattr(args, "template", None))
        else:
            pack(args.folder, args.output, args.include)
    except FileExistsError:
        cli.error("目标已经存在，请指定新目录或新文件")
    except (PluginError, OSError, ValueError, RecursionError, zipfile.LargeZipFile) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
