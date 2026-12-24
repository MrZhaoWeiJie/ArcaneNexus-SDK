"""ProjectPulse uses only the Python standard library and the host SDK."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import stat
import tempfile

import arcane as anx

plugin = anx.Plugin()
plugin.view_file("overview", "项目概览", Path(__file__).parent / "Web" / "index.html",
                 project_only=True, queries=["resource.files", "plugin.workspace"])
plugin.shortcut("overview", "refresh", "重新读取项目概览", key="F8", category_label="项目概览")
plugin.shortcut("overview", "paths", "刷新文件清单", key="F8", mode="paths", category_label="项目概览")


FIELDS = {
    "startView": dict(label="打开时显示", type="string", scope="application", default="overview",
                      choices=[dict(value="overview", label="项目概览"), dict(value="paths", label="文件清单")]),
    "showPaths": dict(label="文件清单显示相对路径", type="bool", scope="project", default=True),
}


def setting(context: anx.Context, args):
    key = args["key"]
    field = FIELDS[key]
    directory = (context.get_application_plugin_path() if field["scope"] == "application"
                 else context.get_plugin_path())
    path = directory / (key + ".json")
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        data = None
    revision = sha256(data).hexdigest() if data is not None else "initial"
    op = args["op"]
    if "expectedRevision" in args and args["expectedRevision"] != revision:
        raise anx.PluginError("配置已变化，请重新读取")
    if op == "read":
        value = json.loads(data) if data is not None else field["default"]
    elif op == "reset":
        path.unlink(missing_ok=True)
        value, revision = field["default"], "initial"
    elif op == "write":
        value = args["value"]
        if type(value) is not type(field["default"]) or (
                "choices" in field and value not in [c["value"] for c in field["choices"]]):
            raise anx.PluginError("无效的设置值")
        directory.mkdir(parents=True, exist_ok=True)
        data = json.dumps(value, ensure_ascii=False).encode()
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
            temp = Path(stream.name)
        try:
            temp.write_bytes(data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        revision = sha256(data).hexdigest()
    else:
        raise anx.PluginError("未知的设置操作")
    return dict(value=value, revision=revision)


plugin.settings({
    "sections": [dict(id="general", label="常规", order=10),
                 dict(id="advanced", label="高级", order=20, scope="project", view="pulseOptions")],
    "fields": [dict(id=key, section="general", **field) for key, field in FIELDS.items()],
    "pages": [dict(id="pulseOptions", html="""
<meta charset="utf-8"><style>
:root{color-scheme:light dark;font:14px system-ui}body{margin:24px}button{padding:6px 14px}
</style>
<h3>文件清单预览</h3><p id="sample"></p>
<button id="change" disabled>切换路径显示方式</button>
<p id="status" role="status"></p>
<script>
const button = document.querySelector("#change"), statusLine = document.querySelector("#status");
let current;
async function apply(edit) {
  button.disabled = true;
  try {
    current = edit ? await arcane.settings.write("showPaths", !current.value, current.revision)
                   : await arcane.settings.read("showPaths");
    document.querySelector("#sample").textContent = current.value ? "素材/场景/夜航.png" : "夜航.png";
    statusLine.textContent = edit ? "已保存。打开的清单会自动刷新。" : "仅应用于当前项目。";
    button.disabled = false;
  } catch(e) { statusLine.textContent = e.message + "。请重新打开此栏目。"; }
}
button.onclick = () => apply(true);
apply(false);
</script>""")],
}, setting)


@plugin.command("menu", "打开项目概览", slot="menu", project_only=True)
@plugin.command("navigation", "项目概览", slot="navigation", project_only=True)
def show_overview(context: anx.Context, args):
    return anx.OpenView("overview")


def note_file(context: anx.Context) -> Path:
    # Each request carries the current project's checked directory. Never cache it.
    if context.plugin_path is None:
        raise anx.PluginError("请先打开项目")
    return context.plugin_path / "note.txt"


def read_note(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {"note": "", "revision": None}
    if (not stat.S_ISREG(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise anx.PluginError("便笺路径不是普通文件")
    data = path.read_bytes()
    try:
        return {"note": data.decode("utf-8"), "revision": sha256(data).hexdigest()}
    except UnicodeDecodeError:
        raise anx.PluginError("便笺不是 UTF-8 文件，请检查原件") from None


@plugin.method("preferences")
def preferences(context: anx.Context, args):
    return {key: setting(context, dict(key=key, op="read"))["value"] for key in FIELDS}


@plugin.method("read")
def read(context: anx.Context, args):
    note = read_note(note_file(context))
    resources = context.subsystem("arcane.resources")
    sessions = context.subsystem("arcane.sessions")
    plugins = context.system("arcane.plugins")
    return {
        **preferences(context, args),
        **note, "project": context.project["name"],
        "file_count": resources["file_count"], "indexing": resources["indexing"],
        "session_count": sessions["session_count"],
        "sessions": [s["title"] or "未命名会话" for s in sessions["sessions"][:6]],
        "plugin_count": plugins["enabled_count"],
    }


@plugin.method("save")
def save(context: anx.Context, args):
    path = note_file(context)
    text = args.get("note")
    if not isinstance(text, str) or "revision" not in args:
        raise anx.PluginError("请先读取便笺并提供文本及其原始版本")
    data = text.encode("utf-8")
    # One worker serializes requests from all tabs. Check the last observed
    # revision before publication so a stale tab cannot overwrite a newer note.
    pending = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(pending.name)
    try:
        with pending:
            pending.write(data)
        if read_note(path)["revision"] != args["revision"]:
            raise anx.PluginError("便笺已在别处更新，请先复制草稿，再重新读取")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return {"revision": sha256(data).hexdigest()}


# This task serves the Web page. An Agent tool needs its own explicit schema
# and validation. See examples/ShotDelivery/shot_service.py in the public SDK.
@plugin.task("inventory")
def inventory(context: anx.Context, args, task: anx.Task):
    """Count visible file types without opening any paths supplied by the page."""
    files = args.get("files")
    if not isinstance(files, list):
        raise anx.PluginError("文件名须为数组")
    counts = Counter()
    task.emit("inventory.started", {"count": len(files)})
    for index, name in enumerate(files):
        task.check_cancelled()
        if not isinstance(name, str):
            raise anx.PluginError("文件名须为文本")
        if index % 64 == 0:
            task.report(index / len(files), f"已统计 {index} 个文件")
        suffix = Path(name).suffix.lower()
        counts[suffix or "无扩展名"] += 1
    task.report(1, f"已统计 {len(files)} 个文件")
    return {"total": len(files), "types": len(counts), "top": counts.most_common(6)}
