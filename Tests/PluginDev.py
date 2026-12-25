"""Run dev.py and the generated plugin through the shipped Python worker."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


SDK = Path(__file__).resolve().parents[1]
DEV = SDK / "Python/dev.py"
RUNNER = SDK / "Python/runner.py"
PLUGIN = "com.example.hello"
FILES = {"plugin.arcanenexus", "main.py", "Web/index.html", "Web/main.js", "Web/style.css"}


class PluginDev(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Arcane 插件测试 ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.source = self.root / "示例"
        self.output = self.root / "插件.arcplugin"

    def cli(self, *args, ok=True):
        run = subprocess.run([sys.executable, "-I", "-B", str(DEV), *args], cwd=self.root,
                             capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0 if ok else 2, run.stderr)
        self.assertNotIn(b"Traceback", run.stderr)

    def test_new_pack_and_call(self):
        self.cli("new", PLUGIN, self.source.name)
        self.cli("pack", self.source, self.output)
        installed = self.root / "installed"
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), FILES)
            self.assertIsNone(package.testzip())
            package.extractall(installed)
        manifest = json.loads((installed / "plugin.arcanenexus").read_bytes())
        self.assertEqual((manifest["id"], manifest["runtime"], manifest["sdkVersion"]), (PLUGIN, "python", 1))
        ctx = {"scope": "global", "plugin_id": PLUGIN, "project": None, "project_path": None,
               "plugin_path": None, "package_path": str(installed), "systems": {}, "subsystems": {}, "plugins": []}
        requests = [
            {"op": "enable", "id": PLUGIN},
            {"op": "command", "method": PLUGIN + ".show", "context": ctx},
            {"op": "call", "method": "hello", "context": ctx, "args": {}},
            {"op": "disable"},
        ]
        run = subprocess.run([sys.executable, "-I", "-B", str(RUNNER), str(installed / manifest["module"])],
                             input=b"".join(json.dumps(request).encode() + b"\n" for request in requests),
                             cwd=installed, capture_output=True, timeout=12)
        self.assertEqual(run.returncode, 0, run.stderr)
        replies = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertTrue(all(reply["ok"] for reply in replies), replies)
        enabled, menu, result, _ = replies
        page, = enabled["result"]["views"]
        self.assertEqual(page["id"], menu["open"])
        self.assertEqual(enabled["result"]["commands"][0]["slot"], "menu")
        self.assertIn('arcane.invoke("hello"', page["html"])
        self.assertNotIn('src="main.js"', page["html"])
        self.assertIn("ArcaneNexus", result["result"]["message"])

    def test_localized_package(self):
        self.cli("pack", SDK / "examples/RenderRoutesPython", self.output)
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()),
                             {"plugin.arcanenexus","main.py","Locales/en-US.json","Locales/zh-CN.json"})
            package.extractall(self.source)
        path = self.source / "plugin.arcanenexus"
        data = json.loads(path.read_bytes())
        invalid = self.root / "invalid.arcplugin"
        for tag, resource in (("en-us","Locales/en-US.json"), ("en-US","Locales/missing.json"),
                              ("en-US","../outside.json"), ("zh-CN","Locales/zh-CN.json"),
                              ("en-US","main.py")):
            spec = {"default":"en-US", "resources":{tag:resource}}
            path.write_text(json.dumps(dict(data,localization=spec)),encoding="utf-8")
            self.cli("pack", self.source, invalid, ok=False)
        path.write_text(json.dumps(data),encoding="utf-8")
        for rows in ('{"a":"A","a":"B"}', '{"a":3}', '{}', '{"k..ey":"hello"}', '{"k":""}'):
            (self.source / "Locales/en-US.json").write_text(rows,encoding="utf-8")
            self.cli("pack", self.source, invalid, ok=False)
            self.assertFalse(invalid.exists())

    def test_language_only_plugin(self):
        source = SDK / "examples/ClangdLite"
        self.cli("pack", source, self.output)
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), {"plugin.arcanenexus", "main.py"})
            package.extractall(self.source)
        manifest = self.source / "plugin.arcanenexus"
        data = json.loads(manifest.read_bytes())
        [server] = data["languageServers"]
        for invalid in ({"command": "../clangd"}, {"command": "start.cmd"}, {"transport": "tcp"},
                        {"languages": []}, {"extensions": ["cpp"]}, {"args": ["x\ny"]}):
            manifest.write_text(json.dumps({**data, "languageServers": [{**server, **invalid}]}), encoding="utf-8")
            self.cli("pack", self.source, self.root / "invalid.arcplugin", ok=False)

    def test_file_pages(self):
        source = SDK / "examples/FileNotes"
        self.cli("pack", source, self.output, "--include", "page.html")
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), {"plugin.arcanenexus", "main.py", "page.html"})
            package.extractall(self.source)
        path = self.source / "plugin.arcanenexus"
        data = json.loads(path.read_bytes())
        frames = [{"op": "enable", "id": data["id"]}, {"op": "disable"}]
        worker = subprocess.run([sys.executable, "-I", "-B", RUNNER, self.source / "main.py"],
                                input=b"".join(json.dumps(frame).encode() + b"\n" for frame in frames),
                                cwd=self.source, capture_output=True, timeout=20, check=True)
        start, end = map(json.loads, worker.stdout.splitlines())
        self.assertTrue(start["ok"] and end["ok"])
        self.assertEqual({view["id"] for view in start["result"]["views"]},
                         {row["page"] for row in data["fileHandlers"]})
        first, second = data["fileHandlers"]
        for invalid in ({"id": second["id"]}, {"page": "other.reader"}, {"extensions": []},
                        {"extensions": ["md"]}, {"sources": ["unknown"]}, {"sources": []}):
            path.write_text(json.dumps({**data, "fileHandlers": [{**first, **invalid}, second]}), encoding="utf-8")
            self.cli("pack", self.source, self.root / "invalid.arcplugin", "--include", "page.html", ok=False)

    def test_projectpulse(self):
        source = SDK / "examples/ProjectPulse"
        self.cli("pack", source, self.output)
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), FILES | {"Locales/en-US.json","Locales/zh-CN.json"})
            for item in package.infolist():
                self.assertEqual(item.external_attr & 0x400, 0)
                self.assertFalse(item.flag_bits & 1)
                self.assertEqual(package.read(item), (source / item.filename).read_bytes())

    def test_no_execution_or_accidental_inclusion(self):
        self.cli("new", PLUGIN, self.source)
        marker = self.root / "executed"
        (self.source / "main.py").write_text(
            f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8")
        for filename in (".env", ".venv/module.py", "key.pem", "tokens.py", "__pycache__/code.pyc",
                         "Web/.env", "Web/.cache/item.js", "Web/node_modules/index.js", "Web/private.key", "Web/dump.json",
                         "notes.zip", "lib/extra.py"):
            path = self.source / filename
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"ignored")
        self.cli("pack", self.source, self.output, "--include", "lib/extra.py")
        self.assertFalse(marker.exists())
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), FILES | {"lib/extra.py"})

    def test_no_overwrite(self):
        self.source.mkdir()
        self.cli("new", PLUGIN, self.source, ok=False)
        self.assertFalse(any(self.source.iterdir()))
        self.source.rmdir()
        self.cli("new", PLUGIN, self.source)
        self.output.write_bytes(b"original")
        self.cli("pack", self.source, self.output, ok=False)
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_bad_manifests(self):
        self.cli("new", PLUGIN, self.source)
        path = self.source / "plugin.arcanenexus"
        valid = json.loads(path.read_bytes())
        (self.root / "outside.py").touch()
        for change in ({"module": "../outside.py"}, {"module": str(self.root / "outside.py")},
                       {"module": "missing.py"}, {"module": "plugin.arcanenexus"}, {"id": "nul.dll"},
                       {"author": "\t"}, {"runtime": "native"}, {"platforms": "Windows"},
                       {"platforms": ["Other"]}, {"sdkVersion": True}, {"dataDirectory": "data"}):
            with self.subTest(change=change):
                path.write_text(json.dumps(dict(valid, **change)), encoding="utf-8")
                self.cli("pack", self.source, self.output, ok=False)
                self.assertFalse(self.output.exists())
        for invalid in (b"{", b"[]" + b" " * 1024 * 1024, b'{"id":"a","id":"b"}'):
            path.write_bytes(invalid)
            self.cli("pack", self.source, self.output, ok=False)

    def test_long_valid_identifier(self):
        self.cli("new", "x"*129, self.source)
        path = self.source / "plugin.arcanenexus"
        data = json.loads(path.read_bytes())
        data["description"] = "中" * 350000
        data["languageServers"] = [
            dict(id=f"lang{i}", command="server", languages=[f"l{n}" for n in range(65)],
                 extensions=[f".x{n}" for n in range(65)], args=["a"*1025] + ["arg"]*64)
            for i in range(17)]
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        self.cli("pack", self.source, self.output)
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(json.loads(package.read("plugin.arcanenexus")), data)

    def test_reject_unsafe_members(self):
        for bad_id in ("../../x", "aux", "bad..id"):
            self.cli("new", bad_id, self.source, ok=False)
            self.assertFalse(self.source.exists())
        self.cli("new", PLUGIN, self.source)
        (self.root / "outside.py").touch()
        (self.source / "secrets.py").touch()
        for extra in ("../outside.py", "main.py", "secrets.py", "Web/main.js"):
            with self.subTest(extra=extra):
                self.cli("pack", self.source, self.output, "--include", extra, ok=False)
                self.assertFalse(self.output.exists())
        os.link(self.root / "outside.py", self.source / "Web/alias.js")
        self.cli("pack", self.source, self.output, ok=False)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
