"""One request's host snapshots. No object here owns a live engine handle."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class PluginError(Exception):
    """A short, non-sensitive explanation suitable for display by the host."""


def _path(value: str | None) -> Path | None:
    if value is None:
        return None
    path = Path(value)
    if not path.is_absolute():
        raise PluginError("宿主未提供绝对路径")
    return path


@dataclass(frozen=True)
class PluginInfo:
    """Package identity and project data location at the time of this request.

    exists refers to the project data directory, independently of enablement.
    Reading another plugin's entry never creates its data directory.
    """

    id: str
    name: str
    version: str
    state: str
    author: str
    category: str
    runtime: str
    package_path: Path
    plugin_path: Path | None
    exists: bool


class Context:
    """Host-provided values for one method, task or command invocation.

    Paths are native Path objects. In global scope project, project_path and
    plugin_path are None. Snapshot dictionaries are private copies. Mutating them
    has no effect on the host. Reacquire them on every call or project switch.
    """

    def __init__(self, payload: dict):
        self._emit = None
        self.scope = payload["scope"]
        self.instance = payload.get("instance")
        self.owner_session = payload.get("owner_session", "")
        self.plugin_id = payload["plugin_id"]
        self.project = payload["project"]
        self.project_path = _path(payload["project_path"])
        self.plugin_path = _path(payload["plugin_path"])
        self.application_plugin_path = _path(payload.get("application_plugin_path"))
        self.package_path = _path(payload["package_path"])
        self.systems = payload["systems"]
        self.subsystems = payload["subsystems"]
        self.plugins = tuple(
            PluginInfo(p["id"], p["name"], p["version"], p["state"],
                       p["author"], p["category"], p["runtime"],
                       _path(p["package_path"]), _path(p["plugin_path"]), p["exists"])
            for p in payload["plugins"]
        )

    def emit(self, name: str, data=None) -> None:
        """Send a JSON message to the calling page, within this callback only.

        A menu command has no page. A background task uses its own task ID
        and cancellation state. Never retain this object for another request.
        """
        if self._emit is None:
            raise PluginError("当前调用没有有效的发起页面")
        self._emit(name, data)

    def system(self, system_id: str) -> dict:
        """Return an application snapshot by exact ID. Missing IDs raise KeyError."""
        return self.systems[system_id]

    def get_project_path(self) -> Path:
        """Return this call's project root or fail explicitly in global scope."""
        if self.project_path is None:
            raise PluginError("请先打开项目")
        return self.project_path

    def get_application_plugin_path(self) -> Path:
        """Plugin-private application data location. Create it only on write."""
        if self.application_plugin_path is None:
            raise PluginError("当前上下文没有应用插件数据目录")
        return self.application_plugin_path

    def get_plugin_path(self, name_or_id: str | None = None) -> Path:
        """Resolve an installed plugin's project data path without creating it."""
        path = self.plugin_path if name_or_id is None else self.plugin(name_or_id).plugin_path
        if path is None:
            raise PluginError("当前作用域没有插件项目目录")
        return path

    def get_package_path(self, name_or_id: str | None = None) -> Path:
        """Resolve the installed code directory, independently of project scope."""
        return self.package_path if name_or_id is None else self.plugin(name_or_id).package_path

    def subsystem(self, system_id: str) -> dict:
        """Return a project snapshot. Global scope has none. Missing IDs raise KeyError."""
        return self.subsystems[system_id]

    def plugin(self, name_or_id: str) -> PluginInfo:
        """Resolve an installed plugin by exact ID first, then unique display name."""
        for item in self.plugins:
            if item.id == name_or_id:
                return item
        matches = [item for item in self.plugins if name_or_id and item.name == name_or_id]
        if not matches:
            raise KeyError(name_or_id)
        if len(matches) > 1:
            raise PluginError("有多个同名插件，请改用插件 ID")
        return matches[0]

    def plugin_exists(self, name_or_id: str) -> bool:
        """Check installation. A disabled plugin is installed. Ambiguity is an error."""
        try:
            self.plugin(name_or_id)
        except KeyError:
            return False
        return True
