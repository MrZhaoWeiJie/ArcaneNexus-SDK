"""Check distribution metadata without importing plugin code or installing anything."""
from __future__ import annotations
from importlib import metadata
import json
from pathlib import Path
import sys
import types

from .context import PluginError


def _parser():
    # Keep the SDK parser private. A plugin may need a different version of
    # packaging itself, and probing must not pre-import any user library.
    if sys.platform == "wasi" or getattr(sys, "_arcane_harmony", False):
        from _arcane_pep508.requirements import Requirement
        return Requirement
    wheels = Path(__file__).resolve().parent.parent / "Tools"
    wheel = next(wheels.glob("packaging-*.whl"), None)
    if wheel is not None:
        module = types.ModuleType("_arcane_pep508")
        module.__path__ = [str(wheel / "packaging")]
        sys.modules.setdefault(module.__name__, module)
        from _arcane_pep508.requirements import Requirement
        return Requirement
    try:
        from packaging.requirements import Requirement
    except ImportError:
        raise PluginError("当前 SDK 缺少 packaging 版本解析库") from None
    return Requirement


def check_requirements(requirements) -> list[dict]:
    """Return the active environment's versions, including absent and conflicting packages."""
    if not isinstance(requirements, (list, tuple)):
        raise PluginError("pythonRequirements 应为依赖名称和版本范围的数组")
    if not requirements:
        return []
    parser = _parser()
    checked = []
    for spec in requirements:
        if not isinstance(spec, str):
            raise PluginError("每条 Python 依赖都需要一个名称和可选版本范围")
        try:
            dep = parser(spec)
        except ValueError as exc:
            raise PluginError(f"无法解析 Python 依赖 {spec} · {exc}") from exc
        if dep.marker and not dep.marker.evaluate():
            continue
        try:
            version = metadata.version(dep.name)
        except metadata.PackageNotFoundError:
            version = None
        status = "missing" if version is None else ("ok" if version in dep.specifier else "conflict")
        checked.append({"name": dep.name, "requirement": spec, "version": version, "status": status})
    return checked


def preflight(folder: Path, plugin_id: str):
    """Resolve the package's own requirements before runpy evaluates the entry point."""
    manifest = folder / "plugin.arcanenexus"
    if not manifest.is_file():
        return
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    checks = check_requirements(data.get("pythonRequirements", []))
    issues = [c["requirement"] + (" 缺失" if c["version"] is None else " 当前为 " + c["version"])
              for c in checks if c["status"] != "ok"]
    if issues:
        if sys.platform == "wasi" or getattr(sys, "_arcane_harmony", False):
            raise PluginError(f"{plugin_id} · Python 依赖未满足 · " + "，".join(issues) +
                              "。首次安装可关闭「安装后启用」。请在 Python 设置中为插件绑定已安装依赖的环境，再回到插件管理中启用。")
        raise PluginError(f"{plugin_id} · Python 依赖未满足 · " + "，".join(issues) +
                          f"。解释器 {sys.executable}。请安装兼容依赖或为插件选择独立环境。")


RESERVED = {"builtin", "private", "default", "system", "ARCANE_PYTHON"}


def read_config(root, *, implicit=None):
    """Read the selected environment and revision. No probes or plugin imports."""
    import hashlib
    import os
    path = root / "Settings/python.json"
    raw = path.read_bytes() if path.is_file() else b""
    value = json.loads(raw.decode("utf-8-sig")) if raw else {
        "default": implicit or ("ARCANE_PYTHON" if os.getenv("ARCANE_PYTHON") else "builtin"),
        "profiles": {}, "bindings": {}}
    if not isinstance(value, dict):
        raise ValueError(f"Python 设置格式无效 · {path}")
    validate(value)
    return value, hashlib.sha256(raw).hexdigest()


def validate(value):
    profiles = value.get("profiles")
    if not isinstance(profiles, dict) or not isinstance(value.get("bindings"), dict):
        raise ValueError("Python 环境列表或绑定无效")
    for key, path in profiles.items():
        if not key.strip() or key in RESERVED or not isinstance(path, str) or not Path(path).is_absolute():
            raise ValueError(f"请为 {key} 提供独立的环境名称和解释器绝对路径")
    names = {"builtin", "ARCANE_PYTHON", "system", *profiles}
    if value.get("default") not in names:
        raise ValueError("所选默认环境不存在")
    for plugin, name in value["bindings"].items():
        if not plugin or name not in names | {"private", "default"}:
            raise ValueError(f"{plugin} 绑定的环境不存在 · {name}")


def selected_name(config, plugin, private, name):
    """Explicit selection, plugin binding, private environment, then application default."""
    name = name or config["bindings"].get(plugin) or ("private" if private else "default")
    if name == "default":
        name = config["default"]
    return name
