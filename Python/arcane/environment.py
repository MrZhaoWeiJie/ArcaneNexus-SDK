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
                              "。请将兼容的纯 Python 依赖装入插件 vendor 目录，更新后重新启用。")
        raise PluginError(f"{plugin_id} · Python 依赖未满足 · " + "，".join(issues) +
                          f"。解释器 {sys.executable}。请安装兼容依赖或为插件选择独立环境。")
