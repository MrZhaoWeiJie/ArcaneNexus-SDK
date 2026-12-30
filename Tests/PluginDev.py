"""Run arcanenexusdev.py and the generated plugin through the shipped Python worker."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


SDK = Path(__file__).resolve().parents[1]
DEV = SDK / "arcanenexusdev.py"
RUNNER = SDK / "Python/runner.py"
PYTHON_WINDOWS = ("--language", "python", "--platform", "windows")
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
        return run.stdout

    def test_help(self):
        self.assertEqual(self.cli(), self.cli("-h"))
        for topic, example in (((), b"help new"), (("new",), b"--lang cpp --platform harmonyos"),
                               (("pack",), b"--include page.html")):
            with self.subTest(topic=topic):
                output = self.cli("help", *topic)
                self.assertEqual(output, self.cli(*topic, "--help"))
                self.assertIn(example, output)
        self.cli("help", "unknown", ok=False)
        self.assertFalse(any(self.root.iterdir()))

    def test_new_requires_language_and_platform(self):
        for options in (("--platform", "windows"), ("--language", "python"),
                        ("--language", "invalid", "--platform", "both"),
                        ("--language", "cpp", "--platform", "invalid")):
            with self.subTest(options=options):
                self.cli("new", self.source, *options, ok=False)
                self.assertFalse(self.source.exists())

    def test_new_worker(self):
        self.cli("new", self.source, "--lang", "cpp", "--platform", "harmonyos",
                 "--runtime", "native-process")
        manifest = json.loads((self.source / "plugin.arcanenexus.in").read_text(encoding="utf-8"))
        self.assertEqual(manifest["runtime"], "native-process")

    def test_new_script_targets(self):
        for language, platform, expected in (
                ("Python", "HarmonyOS", ["HarmonyOS"]),
                ("python", "both", ["Windows", "HarmonyOS"]),
                ("TS", "windows", ["Windows"]),
                ("TypeScript", "harmonyos", ["HarmonyOS"]),
                ("ts", "Both", ["Windows", "HarmonyOS"])):
            with self.subTest(language=language, platform=platform):
                folder = self.root / f"{language}-{platform}"
                self.cli("new", folder, "--lang", language, "--platform", platform)
                manifest = json.loads((folder / "plugin.arcanenexus").read_bytes())
                self.assertRegex(manifest["id"], r"^plugin\.[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}$")
                self.assertEqual(manifest["name"], folder.name)
                self.assertCountEqual(manifest["platforms"], expected)
                if language.lower() == "python":
                    self.assertEqual((manifest["runtime"], manifest["module"]), ("python", "main.py"))
                    self.assertTrue((folder / "main.py").is_file())
                else:
                    self.assertEqual((manifest["runtime"], manifest["module"]), ("javascript", "dist/main.mjs"))
                    self.assertIn(json.dumps(manifest["id"]), (folder / "main.mts").read_text(encoding="utf-8"))
                    self.assertTrue((folder / "tsconfig.json").is_file())

    def test_new_cpp(self):
        name = '工具 "A" @ID@ $<CONFIG>'
        self.cli("new", self.source, "--name", name, "--language", "cpp", "--platform", "both")
        manifest = json.loads((self.source / "plugin.arcanenexus.in").read_bytes())
        self.assertEqual(manifest["name"], name)
        for filename in ("main.cpp", "CMakeLists.txt"):
            self.assertIn(manifest["id"], (self.source / filename).read_text(encoding="utf-8"))

    @unittest.skipUnless((SDK / "examples/HelloArcaneNexus/HarmonyOS").is_dir(), "需要鸿蒙原生页面示例")
    def test_new_arkui(self):
        options = ("--template", "arkui", "--language", "cpp", "--platform", "harmonyos")
        self.cli("new", self.source, *options, "--runtime", "native-process", ok=False)
        self.cli("new", self.source, *options)
        manifest = json.loads((self.source / "plugin.arcanenexus").read_bytes())
        self.assertTrue(manifest["id"].startswith("plugin."))
        self.assertEqual((manifest["name"], manifest["author"]), (self.source.name, ""))
        self.assertEqual(manifest["module"], "libHelloArkUI.so")
        self.assertIn("arcane_harmony_plugin(HelloArkUI ", (self.source / "CMakeLists.txt").read_text(encoding="utf-8"))
        self.assertIn("ARCANE_PACKAGE_ID", (self.source / "Card.cpp").read_text(encoding="utf-8"))
        self.assertTrue((self.source / "Palette.h").is_file())
        self.assertEqual(manifest["fileHandlers"][0]["page"], manifest["id"] + ".text")

    @unittest.skipUnless((SDK / "examples/HelloArcaneNexus/Windows").is_dir(), "需要 Windows 原生示例")
    def test_new_winui(self):
        self.cli("new", self.source, "--template", "winui", "--language", "cpp", "--platform", "windows")
        manifest = json.loads((self.source / "plugin.arcanenexus").read_bytes())
        code = (self.source / "HelloWinUI.cpp").read_text(encoding="utf-8")
        self.assertNotIn("example.hello.native", code)
        self.assertIn(json.dumps(manifest["id"]), code)
        self.assertIn("ARCANE_PLUGIN_NATIVE_PAGES_V1", code)
        self.assertTrue((self.source / "Palette.h").is_file())
        self.assertEqual(manifest["fileHandlers"][0]["page"], manifest["id"] + ".text")
        for file in manifest["localization"]["resources"].values():
            strings = json.loads((self.source / file).read_bytes())
            self.assertEqual(strings[manifest["textKey"] + ".Name"], self.source.name)

    def test_identity_belongs_to_project(self):
        other = self.root / "另一个目录" / self.source.name
        name = '记账 "A" <B> & @ID@'
        for directory in (self.source, other):
            self.cli("new", directory, "--name", name, *PYTHON_WINDOWS)
        path = self.source / "plugin.arcanenexus"
        data = json.loads(path.read_bytes())
        self.assertEqual(data["name"], name)
        self.assertNotEqual(data["id"], json.loads((other / path.name).read_bytes())["id"])
        self.assertIn("&lt;B&gt; &amp; @ID@", (self.source / "Web/index.html").read_text(encoding="utf-8"))
        self.cli("pack", self.source, self.output)
        path.write_text(json.dumps(dict(data, name="改名", version="2.0.0")), encoding="utf-8")
        (self.source / "main.py").write_text("# changed\n", encoding="utf-8")
        moved = self.source.rename(self.root / "moved")
        update = self.root / "update.arcplugin"
        self.cli("pack", moved, update)
        for output in (self.output, update):
            with zipfile.ZipFile(output) as package:
                self.assertEqual(json.loads(package.read(path.name))["id"], data["id"])

    def test_new_pack_and_call(self):
        self.cli("new", self.source.name, *PYTHON_WINDOWS)
        plugin_id = json.loads((self.source / "plugin.arcanenexus").read_bytes())["id"]
        self.cli("pack", self.source, self.output)
        installed = self.root / "installed"
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()), FILES)
            self.assertIsNone(package.testzip())
            package.extractall(installed)
        manifest = json.loads((installed / "plugin.arcanenexus").read_bytes())
        self.assertEqual((manifest["id"], manifest["runtime"], manifest["sdkVersion"]), (plugin_id, "python", 1))
        self.assertEqual(manifest["platforms"], ["Windows"])
        ctx = {"scope": "global", "plugin_id": plugin_id, "project": None, "project_path": None,
               "plugin_path": None, "package_path": str(installed), "systems": {}, "subsystems": {}, "plugins": []}
        requests = [
            {"op": "enable", "id": plugin_id},
            {"op": "command", "method": plugin_id + ".show", "context": ctx},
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
        self.cli("pack", SDK / "examples/HelloArcaneNexus", self.output)
        with zipfile.ZipFile(self.output) as package:
            self.assertEqual(set(package.namelist()),
                             {"plugin.arcanenexus","main.py","Web/index.html","Web/main.js","Web/style.css",
                              "Locales/en-US.json","Locales/zh-CN.json"})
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

    def test_pack_target_platforms(self):
        self.source.mkdir()
        manifest = self.source / "plugin.arcanenexus"
        for number, (runtime, module, platforms, accepted) in enumerate((
                ("python", "main.py", ["HarmonyOS"], True),
                ("javascript", "main.mjs", ["HarmonyOS"], True),
                ("native", "libTool.so", ["HarmonyOS"], True),
                ("native", "libTool.so", ["Windows", "HarmonyOS"], True),
                ("native", "Tool.dll", ["Windows"], True),
                ("native-process", "Tool.dll", ["Windows"], True),
                ("native", "libTool.so", ["Windows"], False),
                ("native", "Tool.dll", ["HarmonyOS"], False),
                ("native-process", "Tool.dll", ["HarmonyOS"], False),
                ("native-process", "libTool.so", ["Windows"], False),
                ("native-process", "libTool.so", ["HarmonyOS"], True))):
            with self.subTest(runtime=runtime, module=module, platforms=platforms):
                data = dict(id="example.tool", name="Tool", version="1.0.0", sdkVersion=1,
                            runtime=runtime, module=module, platforms=platforms)
                manifest.write_text(json.dumps(data), encoding="utf-8")
                (self.source / module).write_bytes(b"module bytes")
                output = self.root / f"{number}.arcplugin"
                self.cli("pack", self.source, output, ok=accepted)
                self.assertEqual(output.exists(), accepted)
                if accepted:
                    with zipfile.ZipFile(output) as package:
                        self.assertEqual(json.loads(package.read(manifest.name)), data)
                        self.assertEqual(package.read(module), b"module bytes")

    def test_pack_standalone_window(self):
        self.source.mkdir()
        manifest = self.source / "plugin.arcanenexus"
        base = dict(id="example.window", name="Window", version="1.0.0", sdkVersion=1,
                    runtime="native", module="Window.dll", platforms=["Windows"],
                    option="--example.view", dataDirectory="Example")
        for number, change in enumerate(({}, {"option": ""}, {"dataDirectory": ""},
                {"option": "--."}, {"option": "--view arg"}, {"dataDirectory": "../data"},
                {"dataDirectory": "NUL.txt"}, {"runtime": "native-process"},
                {"module": "libWindow.so", "platforms": ["HarmonyOS"]})):
            with self.subTest(change=change):
                data = dict(base, **change)
                manifest.write_text(json.dumps(data), encoding="utf-8")
                (self.source / data["module"]).write_bytes(b"module bytes")
                output = self.root / f"{number}.arcplugin"
                self.cli("pack", self.source, output, ok=not change)
                self.assertEqual(output.exists(), not change)
                if not change:
                    with zipfile.ZipFile(output) as package:
                        self.assertEqual(json.loads(package.read(manifest.name)), base)

    def test_no_execution_or_accidental_inclusion(self):
        self.cli("new", self.source, *PYTHON_WINDOWS)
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
        self.cli("new", self.source, *PYTHON_WINDOWS, ok=False)
        self.assertFalse(any(self.source.iterdir()))
        self.source.rmdir()
        self.cli("new", self.source, *PYTHON_WINDOWS)
        self.output.write_bytes(b"original")
        self.cli("pack", self.source, self.output, ok=False)
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_bad_manifests(self):
        self.cli("new", self.source, *PYTHON_WINDOWS)
        path = self.source / "plugin.arcanenexus"
        valid = json.loads(path.read_bytes())
        (self.root / "outside.py").touch()
        for change in ({"module": "../outside.py"}, {"module": str(self.root / "outside.py")},
                       {"module": "missing.py"}, {"module": "plugin.arcanenexus"}, {"id": "nul.dll"},
                       {"id": "../../x"}, {"id": "aux"}, {"id": "bad..id"}, {"id": ""},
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
        self.cli("new", self.source, *PYTHON_WINDOWS)
        path = self.source / "plugin.arcanenexus"
        data = json.loads(path.read_bytes())
        data["id"] = "x" * 129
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
        self.cli("new", self.source, *PYTHON_WINDOWS)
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
