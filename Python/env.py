"""ArcaneNexus Python settings, shared by the workbench and standalone CLI.

Reading configuration never imports plugins, runs a detected interpreter, or
installs a package. A probe is explicit. Preferences apply to the next launch.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import uuid
import zipfile

SDK = Path(__file__).resolve().parent
sys.path.insert(0, str(SDK))
from arcane.environment import check_requirements
from arcane.objects import packet, read_packet

BUILTIN = SDK / "Runtime/python.exe"
# Optional version manager. Download the official Windows wheel only when
# the user asks to create a managed environment. Never add it to the SDK.
UV_WHEEL = ("https://files.pythonhosted.org/packages/bf/58/"
            "06a44d31faa6c149eb8ff52b5f8788a1a7ab49a99600d648c49c96d0f53d/"
            "uv-0.14.0-py3-none-win_amd64.whl")
UV_SHA256 = "bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3"
# DeriveCapabilitySidsFromName("ArcaneNexus.pythonLibraries") · see StdioProcess.cpp
LIBRARIES = "S-1-15-3-1024-495000920-2828272097-4284045933-1939020639-974169344-4063339332-1493571686-4290434353"
RESERVED = {"builtin", "private", "default", "system", "ARCANE_PYTHON"}


def read_config(root):
    path = root / "Settings/python.json"
    raw = path.read_bytes() if path.is_file() else b""
    value = json.loads(raw.decode("utf-8-sig")) if raw else {
        "default": "ARCANE_PYTHON" if os.getenv("ARCANE_PYTHON") else "builtin",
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


def save_config(root, value, revision):
    import msvcrt
    validate(value)
    path = root / "Settings/python.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / "python.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if read_config(root)[1] != revision:
            raise ValueError("Python 设置已在其他窗口更新，请刷新后重试")
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            tmp = Path(temp.name)
            try:
                temp.write((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())
                temp.flush()
                os.fsync(temp.fileno())
            finally:
                temp.close()
        try:
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def private_python(folder):
    if folder:
        for rel in (".venv/Scripts/python.exe", "Python/python.exe"):
            path = Path(folder) / rel
            if path.is_file():
                return path
    return None


def path_interpreters():
    """Skip Store aliases without hiding usable entries later on PATH."""
    for component in os.get_exec_path():
        folder = Path(os.path.expandvars(component.strip('"')))
        if not folder.is_absolute():
            continue
        exe = folder / "python.exe"
        if "microsoft\\windowsapps\\" not in str(exe).lower() and exe.is_file():
            yield str(exe)


def resolve(root, config, plugin="", package="", name="", *, require=True):
    private = private_python(package) if plugin else None
    name = name or config["bindings"].get(plugin) or ("private" if private else "default")
    if name == "default":
        name = config["default"]
    if name == "builtin":
        path = BUILTIN
    elif name == "private":
        path = private
    elif name == "system":
        path = next(path_interpreters(), None)
    elif name == "ARCANE_PYTHON":
        path = os.getenv(name)
    else:
        path = config["profiles"].get(name)
    if require and (not path or not Path(path).is_absolute() or not Path(path).is_file()):
        raise FileNotFoundError(f"{plugin or 'Python'} · 环境 {name} 未找到解释器 · {path or ''}。请在设置中重新绑定。")
    shared = root / "Python/cp313-win_amd64/Lib/site-packages"
    return {"name": name, "executable": str(path or ""),
            "packages": str(shared) if path and Path(path) == BUILTIN else ""}


def inventory(root, config):
    # Only read top-level manifests from the three application plugin roots.
    entries = {}
    issues = []
    for base in (SDK.parent.parent / "Plugins", root / "Plugins", root / "InstalledPlugins"):
        if not base.is_dir():
            continue
        for manifest in sorted(base.glob("*/plugin.arcanenexus")):
            try:
                obj = json.loads(manifest.read_text(encoding="utf-8-sig"))
                if obj.get("runtime") != "python":
                    continue
                key = obj["id"]
                title = obj.get("name") or key
                if not isinstance(key, str) or not key or not isinstance(title, str):
                    raise ValueError("Python 插件的 id 和 name 需要是非空字符串")
                entries[key] = {"plugin": key, "package": str(manifest.parent), "title": title,
                                "private": bool(private_python(manifest.parent)),
                                "requirements": obj.get("pythonRequirements", [])}
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                issues.append(f"{manifest} · {exc}")
    for item in entries.values():
        item.update(resolve(root, config, item["plugin"], item["package"], require=False))
    return list(entries.values()), issues


def discover(root):
    """Enumerate interpreter paths, without launching them or searching disks."""
    import winreg
    def keys(key):
        for i in range(winreg.QueryInfoKey(key)[0]):
            yield winreg.EnumKey(key, i)
    paths = {os.getenv("ARCANE_PYTHON"), *path_interpreters()}
    paths.update(str(exe) for exe in (root / "Python/Environments").glob("*/Scripts/python.exe"))
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        with contextlib.suppress(OSError), winreg.OpenKey(hive, r"SOFTWARE\Python") as base:
            for vendor in keys(base):
                with contextlib.suppress(OSError), winreg.OpenKey(base, vendor) as dist:
                    for tag in keys(dist):
                        with contextlib.suppress(OSError), winreg.OpenKey(dist, tag + r"\InstallPath") as install:
                            try:
                                paths.add(winreg.QueryValueEx(install, "ExecutablePath")[0])
                            except OSError:
                                paths.add(str(Path(winreg.QueryValueEx(install, "")[0]) / "python.exe"))
    return sorted(str(path) for path in {Path(p) for p in paths if isinstance(p, str) and p}
                  if path.is_absolute() and "microsoft\\windowsapps\\" not in str(path).lower() and path.is_file())


def worker(req):
    """Runs under the interpreter selected by the user, including its own ABI."""
    packages = req.get("packages")
    if packages:
        sys.path.append(packages)
    if req["op"] == "check":
        results = {}
        for item in req["plugins"]:
            try:
                results[item["plugin"]] = {"dependencies": check_requirements(item["requirements"])}
            except Exception as error:
                results[item["plugin"]] = {"error": str(error)}
        return {"python": sys.executable, "version": sys.version.split()[0], "plugins": results,
                "packages": packages or next((p for p in sys.path if p.endswith("site-packages")), "")}
    if req["op"] != "install" or not req["requirements"]:
        raise ValueError("请指定要安装的依赖")
    args = ["install", "--disable-pip-version-check", "--no-input"]
    if packages:
        # No system or user site changes. Only this new per-ABI application
        # library gets a private read/execute capability for project workers.
        target = Path(packages)
        target.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or getattr(target, "is_junction", lambda: False)():
            raise ValueError("内置库目录为重定向路径，请改用自选解释器")
        subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32/icacls.exe"), str(target),
                        "/grant:r", f"*{LIBRARIES}:(OI)(CI)RX"], check=True, stdout=subprocess.DEVNULL)
        # pip --target ignores the installed versions and can leave two
        # .dist-info directories after a change. A regular isolated prefix
        # lets pip inspect and replace the old distribution normally.
        args.extend(["--prefix", str(target.parent.parent), "--no-user"])
        sys.path.insert(0, str(next((SDK / "Tools").glob("pip-*.whl"))))
    if req.get("offline"):
        args.extend(["--no-index", "--find-links", req["offline"]])
    if req.get("upgrade"):
        args.append("--upgrade")
    sys.argv = ["pip", *args, "--", *req["requirements"]]
    runpy.run_module("pip", run_name="__main__")


def launch(selected, **req):
    req["packages"] = selected["packages"]
    process = subprocess.run([selected["executable"], "-I", "-B", "-X", "utf8", str(SDK / "env.py"), "worker"],
                             input=json.dumps(req).encode(), capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    output = (process.stdout + process.stderr).decode("utf-8", "replace").strip()
    if process.returncode:
        raise RuntimeError(output or f"Python exited with {process.returncode}")
    if req["op"] == "install":
        return {"message": output}
    return json.loads(process.stdout)


def version_manager(root):
    """Obtain the optional manager, preserving its notices alongside it."""
    tools = root / "Python/Tools/uv-0.14.0"
    executable = tools / "uv.exe"
    if executable.is_file():
        return executable
    tools.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tools) as folder:
        folder = Path(folder)
        wheel = folder / "uv.whl"
        with urllib.request.urlopen(UV_WHEEL) as response, wheel.open("wb") as file:
            shutil.copyfileobj(response, file)
        digest = hashlib.sha256()
        with wheel.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != UV_SHA256:
            raise ValueError("下载的 uv 校验失败，请检查网络和下载源")
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                if name.endswith("/scripts/uv.exe") or (".dist-info/licenses/" in name and not name.endswith("/")):
                    with archive.open(name) as src, (folder / Path(name).name).open("wb") as dest:
                        shutil.copyfileobj(src, dest)
        for item in folder.iterdir():
            if item.name not in ("uv.whl", "uv.exe"):
                os.replace(item, tools / item.name)
        if not executable.is_file():
            os.replace(folder / "uv.exe", executable)
    return executable


def create_environment(root, config, req):
    # A display name may be renamed or contain characters invalid in paths.
    # Keep an app-managed location independent of the label when left blank.
    dest = Path(req.get("destination") or root / "Python/Environments" / uuid.uuid4().hex)
    if not dest.is_absolute() or dest.exists():
        raise ValueError("请提供新环境的绝对目录，避免覆盖已有环境")
    editor = os.environ.copy()
    version = (req.get("version") or "").strip()
    if version:
        # Only this explicit action may download a new Python. Leave PATH,
        # the Windows registry and pre-existing installations untouched.
        manager = version_manager(root)
        editor.update(UV_PYTHON_INSTALL_DIR=str(root / "Python/Interpreters"),
                      UV_PYTHON_BIN_DIR=str(root / "Python/Tools/bin"),
                      UV_CACHE_DIR=str(root / "Python/Cache"), UV_PYTHON_NO_REGISTRY="1")
        args = [str(manager), "venv", "--no-config", "--no-project", "--no-progress", "--managed-python",
                "--seed", "--python", version, str(dest)]
    else:
        base = resolve(root, config, name=req.get("name"))
        if base["packages"]:
            raise ValueError("内置版不包含 venv。请选择已安装的 Python，或填写要下载的版本。")
        args = [base["executable"], "-I", "-B", "-X", "utf8", "-m", "venv", str(dest)]
    completed = subprocess.run(args, env=editor, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if completed.returncode:
        raise RuntimeError(completed.stderr.decode("utf-8", "replace") or f"创建失败 · {completed.returncode}")
    executable = dest / "Scripts/python.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"环境缺少解释器 · {executable}")
    return {"executable": str(executable)}


def dispatch(req):
    root = Path(req["data"]).absolute()
    config, revision = read_config(root)
    op = req["op"]
    if op == "resolve":
        return resolve(root, config, req.get("plugin"), req.get("package"), req.get("name"))
    if op == "discover":
        return discover(root)
    if op == "save":
        save_config(root, req["config"], req["revision"])
        config, revision = read_config(root)
    if op == "venv":
        return create_environment(root, config, req)
    if op == "install":
        selected = resolve(root, config, req.get("plugin"), req.get("package"), req.get("name"))
        return launch(selected, op="install", requirements=req["requirements"],
                      offline=req.get("offline"), upgrade=req.get("upgrade"))
    if op not in ("list", "check", "save"):
        raise ValueError(f"未知操作 {op}")
    plugins, issues = inventory(root, config)
    profiles = {name: resolve(root, config, name=name, require=False)
                for name in ["builtin", *config["profiles"], "system", "ARCANE_PYTHON"]}
    profiles = {name: info for name, info in profiles.items()
                if info["executable"] or name == config["default"] or name in config["bindings"].values()}
    result = {"config": config, "revision": revision, "profiles": profiles, "plugins": plugins, "issues": issues}
    if op == "check":
        groups = {}
        for item in [*profiles.values(), *plugins]:
            if not item["executable"]:
                item["error"] = f"未找到 Python 环境 · {item['name']}"
            elif item["name"] in ("system", "ARCANE_PYTHON") and item["name"] != config["default"] and \
                    item["name"] not in config["bindings"].values():
                continue
            else:
                groups.setdefault(Path(item["executable"]), []).append(item)
        for path, items in groups.items():
            try:
                probe = launch(items[0], op="check", plugins=[i for i in items if "plugin" in i])
                for item in items:
                    item.update(version=probe["version"], packages=probe["packages"])
                    if "plugin" in item:
                        item.update(probe["plugins"][item["plugin"]])
            except Exception as error:
                for item in items:
                    item["error"] = f"{path} · {error}"
    return result


def main():
    if sys.argv[1:] == ["worker"]:
        answer = worker(json.load(sys.stdin.buffer))
        print(json.dumps(answer))
        return
    if sys.argv[1:] == ["rpc"]:
        try:
            req, _ = read_packet(sys.stdin.buffer)
            result = {"result": dispatch(req)}
        except Exception as exc:
            result = {"error": str(exc)}
        sys.stdout.buffer.writelines(packet(result, b""))
        sys.stdout.buffer.flush()
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=str(Path(os.getenv("LOCALAPPDATA", ".")) / "ArcaneNexus"))
    parser.add_argument("op", choices=("list", "discover", "check", "install", "venv", "resolve", "save"))
    parser.add_argument("--name", default="", help="environment name, defaults to the active selection")
    parser.add_argument("--plugin")
    parser.add_argument("--package")
    parser.add_argument("--destination", help="new venv directory, defaults to an app-managed folder")
    parser.add_argument("--version", help="venv: download a Python version with uv instead of using --name")
    parser.add_argument("--offline", help="local wheel directory instead of an index")
    parser.add_argument("--upgrade", action="store_true")
    parser.add_argument("requirements", nargs="*")
    args = vars(parser.parse_intermixed_args())
    if args["op"] == "save":
        # Accept the edited config and revision from a previous list/check.
        values = json.load(sys.stdin.buffer)
        args.update(config=values["config"], revision=values["revision"])
    print(json.dumps(dispatch(args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
