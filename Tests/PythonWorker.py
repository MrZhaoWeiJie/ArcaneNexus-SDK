"""Black-box tests for the shipped worker, ProjectPulse and HelloArcaneNexus."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest


SDK = Path(__file__).resolve().parents[1]
EXAMPLE = SDK / "examples/ProjectPulse"
RUNNER = SDK / "Python/runner.py"
ID = "example.projectpulse"


def language(tag):
    return dict(language=tag,locale=tag,supported=["en-US","zh-CN"],
                strings=json.loads((EXAMPLE / f"Locales/{tag}.json").read_bytes()))


ENABLE = {"op": "enable", "id": ID, "state": language("zh-CN")}
DISABLE = {"op": "disable"}


def request(context, method, **args):
    return {"op": "call", "method": method, "args": args, "context": context}


def command(context, name):
    return {"op": "command", "method": f"{ID}.{name}", "args": {}, "context": context}


class PythonWorker(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="Arcane 插件 ")
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve()
        self.main = self.base / "main.py"

    def context(self, project_name="甲"):
        project = self.base / project_name if project_name else None
        folder = project / ".arcaneNexus/Plugins" / ID if project else None
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
        row = {"id": ID, "name": "概览", "version": "1", "author": "作者", "runtime": "python",
               "category": "示例", "package_path": str(EXAMPLE), "state": "enabled",
               "plugin_path": str(folder) if folder else None, "exists": bool(folder)}
        return {
            "scope": project_name or "global", "owner_session": "test", "instance": "tab.1",
            "plugin_id": ID, "project_path": str(project) if project else None,
            "project": {"id": project_name, "name": project_name} if project else None,
            "application_plugin_path": str(self.base / "app" / ID),
            "plugin_path": row["plugin_path"], "package_path": row["package_path"], "plugins": [row],
            "systems": {"arcane.plugins": {"enabled_count": 1}},
            "subsystems": {
                "arcane.resources": {"indexing": False, "file_count": 7},
                "arcane.sessions": {"sessions": [{"title": "测试会话"}], "session_count": 1},
            } if project else {},
        }

    def exchange(self, *messages, script=None):
        entry = EXAMPLE / "main.py"
        if script is not None:
            self.main.write_text(script, encoding="utf-8")
            entry = self.main
        payload = b"".join(json.dumps(m, ensure_ascii=False).encode() + b"\n" for m in messages)
        result = subprocess.run([sys.executable, "-I", "-u", "-B", str(RUNNER), str(entry)],
                                cwd=self.base, input=payload, capture_output=True, timeout=12)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), len(messages), result.stderr)
        return [json.loads(line) for line in lines]

    def duplex(self, entry):
        process = subprocess.Popen([sys.executable, "-I", "-u", "-B", str(RUNNER), str(entry)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, cwd=self.base)
        timer = threading.Timer(12, process.kill)
        timer.start()

        def close():
            timer.cancel()
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=3)
        self.addCleanup(close)

        def exchange(message=None):
            if message is not None:
                process.stdin.write(json.dumps(message).encode() + b"\n")
                process.stdin.flush()
            return json.loads(process.stdout.readline())
        return exchange

    def test_runtime_language(self):
        script = """
from arcane import Language, Plugin
plugin = Plugin()
seen = []
@plugin.on_language_changed
def change(state: Language):
    assert plugin.language is state
    try:
        state.strings['title'] = 'bad'
        raise AssertionError('mutable catalog')
    except TypeError:
        pass
    seen.append([state.language, state.locale, state.text("title"), state.text("missing"), state.text("absent","-")])
@plugin.method("read")
def read(ctx,args):
    return [plugin.language.supported,seen]
"""
        en = dict(language="fr-FR",locale="en-US",supported=["en-US","zh-CN"],strings={"title":"Title"})
        zh = dict(en,language="zh-CN",locale="zh-CN",strings={"title":"标题"})
        start, invalid, _, duplicate, result, stopped = self.exchange(
            dict(ENABLE,state=en), dict(op="language",state=dict(en,locale="xx")),
            dict(op="language",state=zh),dict(op="language",state=zh),
            request(self.context(),"read"),DISABLE,script=script)
        self.assertTrue(start["ok"] and duplicate["ok"] and stopped["ok"])
        self.assertFalse(invalid["ok"])
        self.assertEqual(result["result"], [en["supported"],[
            ["fr-FR","en-US","Title","missing","-"], ["zh-CN","zh-CN","标题","missing","-"]]])

    def test_palette_tool_and_page(self):
        package = SDK / "examples/HelloArcaneNexus"
        manifest = json.loads((package / "plugin.arcanenexus").read_text(encoding="utf-8"))
        enable = {"op": "enable", "id": manifest["id"], "state":dict(language="en-US",locale="en-US",
                  supported=["en-US","zh-CN"],strings=json.loads((package/"Locales/en-US.json").read_bytes()))}
        context = dict(self.context(), plugin_id=manifest["id"], call_id="step")
        query = dict(request(context, "color_hex", rgb=255), op="tool", channel="agent-1")
        for _ in range(2):  # re-enabling always creates a fresh process
            send = self.duplex(package / manifest["module"])
            result = send(enable)["result"]
            self.assertEqual(len(result["views"]), 1)
            tool, = result["tools"]
            self.assertTrue(tool["projectOnly"])
            self.assertFalse(tool["capabilityQuery"])
            self.assertFalse(tool["recommendOnReference"])
            self.assertEqual(tool["schema"]["required"], ["rgb"])
            self.assertFalse(tool["schema"]["additionalProperties"])
            for op in ("command", "call", "start"):
                self.assertFalse(send(dict(query, op=op))["ok"])
            self.assertFalse(send(dict(query, context=dict(context, project_path=None)))["ok"])
            self.assertFalse(send(dict(query, method="other"))["ok"])
            for rgb in (-1, 255):
                task = send(dict(query, args={"rgb": rgb}))["result"]["id"]
                progress, result = send(), send()
                self.assertEqual((progress["event"], progress["task"]), ("progress", task))
                self.assertEqual((result["channel"], result["task"]), ("agent-1", task))
                if rgb < 0:
                    self.assertEqual(result["event"], "error")
                    self.assertIn("16777215", result["data"])
                else:
                    self.assertEqual(result["event"], "complete")
                    self.assertEqual(result["data"], {"rgb": rgb, "hex": "#0000FF"})
            self.assertTrue(send(DISABLE)["ok"])

    def test_tool_cancellation_large_reply_and_session_context(self):
        self.main.write_text("""
import arcane as anx
from pathlib import Path
from threading import Event
from time import sleep
plugin = anx.Plugin()
stopped = Event()
@plugin.tool("inspect", description="test", parameters={"mode":{"type":"string"}}, project_only=False)
def inspect(context: anx.ToolContext, args):
    if args["mode"] == "wait":
        context.report(0)
        try:
            while True:
                context.check_cancelled()
                sleep(0.01)
        finally:
            Path(context.call_id).touch()
            stopped.set()
    if args["mode"] == "big":
        return "x" * (1024 * 1024 + 1)
    if args["mode"] == "large":
        return "x" * 65536
    if args["mode"] == "send":
        context.emit("event")
    assert stopped.wait(2)
    return [context.scope, context.session_id, context.call_id, str(context.plugin_path)]

@plugin.on_disable
def cleanup():
    assert Path("disable-pending").exists()
    Path("cleanup").touch()
""", encoding="utf-8")
        send = self.duplex(self.main)
        self.assertTrue(send(ENABLE)["ok"])
        for mode in ("wait", "big", "large", "send", "scope"):
            payload = dict(self.context(""), call_id=mode)
            query = dict(request(payload, "inspect", mode=mode), op="tool", channel=mode)
            task = send(query)["result"]["id"]
            result = send()
            self.assertEqual(result["task"], task)
            if mode == "wait":
                self.assertEqual(result["event"], "progress")
                self.assertTrue(send({"op": "close", "channel": mode})["ok"])
            elif mode == "big":
                self.assertEqual(len(result["data"]), 1024*1024+1)
            elif mode == "send":
                self.assertEqual(result["event"], "error")
            elif mode == "large":
                self.assertEqual(len(result["data"]), 65536)
            else:
                self.assertEqual(result["data"], ["global", "test", "scope", "None"])
        self.assertTrue((self.base / "wait").is_file())
        payload = dict(self.context("乙"), call_id="disable-pending")
        query = dict(request(payload, "inspect", mode="wait"), op="tool", channel="new")
        self.assertTrue(send(query)["ok"])
        self.assertEqual(send()["event"], "progress")
        self.assertTrue(send(DISABLE)["ok"])
        self.assertTrue((self.base / "cleanup").is_file())

    def test_example_registers_and_opens(self):
        manifest = json.loads((EXAMPLE / "plugin.arcanenexus").read_text(encoding="utf-8"))
        self.assertEqual((manifest["id"], manifest["runtime"], manifest["module"]),
                         (ID, "python", "main.py"))
        ctx = self.context()
        enabled, menu, nav, disabled = self.exchange(
            ENABLE, command(ctx, "menu"), command(ctx, "navigation"), DISABLE)
        page, = enabled["result"]["views"]
        self.assertEqual(page["id"], ID + ".overview")
        self.assertEqual([(item["id"], item["key"], item["mode"]) for item in page["shortcuts"]],
                         [("refresh", "F8", ""), ("paths", "F8", "paths")])
        self.assertTrue(page["projectOnly"])
        self.assertIn("arcane.invoke", page["html"])
        self.assertIn("arcane.language.onChanged", page["html"])
        self.assertIn("arcane.language.onChanged", enabled["result"]["settings"]["pages"][0]["html"])
        self.assertIn("arcane.startTask", page["html"])
        self.assertNotIn("chrome.webview", page["html"])
        self.assertEqual(page["queries"], ["resource.query", "plugin.workspace"])
        self.assertEqual({c["slot"] for c in enabled["result"]["commands"]}, {"menu", "navigation"})
        self.assertEqual(menu["open"], page["id"])
        self.assertEqual(nav["open"], page["id"])
        self.assertTrue(disabled["ok"])

    def test_projectpulse_language_change(self):
        en = language("en-US")
        zh = language("zh-CN")
        self.assertEqual(set(en["strings"]),set(zh["strings"]))
        ctx = self.context()
        read, invalid = request(ctx,"read"), request(ctx,"save",note=1,revision=None)
        enabled, _, error, switched, second, command_error, _ = self.exchange(
            dict(ENABLE,state=en),read,invalid,dict(op="language",state=zh),read,invalid,DISABLE)
        self.assertTrue(enabled["ok"] and switched["ok"])
        self.assertIn("Read the note", error["error"])
        self.assertIn("便笺", command_error["error"])
        self.assertEqual(second["result"]["project"],"甲")
        for item in enabled["result"]["commands"]:
            self.assertIn("Workbench.Contribution."+item["id"],en["strings"])
        for item in enabled["result"]["views"]:
            self.assertIn("Workbench.View."+item["id"],en["strings"])

    def test_projectpulse_all_visible_names(self):
        send = self.duplex(EXAMPLE / "main.py")
        self.assertTrue(send(ENABLE)["ok"])
        names = ["子目录/" + "稿" * 60 + f"/{i}.txt" for i in range(4097)] + ["末项.pdf"]
        ack = send(dict(request(self.context(), "inventory", files=names), op="start", channel="tab"))
        ident = ack["result"]["id"]
        while True:
            event = send()
            self.assertEqual(event["task"], ident)
            if event["event"] not in ("message", "progress"):
                break
        self.assertEqual(event["event"], "complete")
        self.assertEqual(event["data"], {"total":4098, "types":2, "top":[[".txt",4097],[".pdf",1]]})
        self.assertTrue(send(DISABLE)["ok"])

    def test_pulse_settings_scope_conflict_reset_and_restart(self):
        a, b, g = self.context(), self.context("乙"), self.context(None)

        def change(ctx, key, op="read", **options):
            return dict(op="setting", method="settings", context=ctx, args=dict(key=key, op=op, **options))

        enabled, initial, start, paths, stale, first, other, _ = self.exchange(
            ENABLE, change(g, "startView"), change(g, "startView", "write", value="paths"),
            change(a, "showPaths", "write", value=False),
            change(a, "showPaths", "write", value=True, expectedRevision="initial"),
            request(a, "read"), request(b, "read"), DISABLE)
        self.assertEqual(len(enabled["result"]["settings"]["sections"]), 2)
        self.assertEqual(initial["result"]["value"], "overview")
        self.assertEqual(start["result"]["value"], "paths")
        self.assertFalse(paths["result"]["value"])
        self.assertFalse(stale["ok"])
        self.assertFalse(first["result"]["showPaths"])
        self.assertTrue(other["result"]["showPaths"])
        self.assertEqual(other["result"]["startView"], "paths")
        _, item, reset, bad, _ = self.exchange(
            ENABLE, change(a, "showPaths"), change(a, "showPaths", "reset"),
            change(g, "startView", "write", value="unknown"), DISABLE)
        self.assertEqual(item["result"], paths["result"])
        self.assertTrue(reset["result"]["value"])
        self.assertFalse(bad["ok"])

    def test_settings_only_int64(self):
        entry = """
import arcane
plugin = arcane.Plugin()
def handle(ctx, args):
    assert type(args["value"]) is int
    return dict(value=args["value"])
plugin.settings(dict(sections=[dict(id="general",label="常规")],
    fields=[dict(id="n",label="序号",section="general",type="int64",default=2**63-1)]),handle)
"""
        def write(value):
            return dict(op="setting", method="settings", context=self.context(None),
                        args=dict(key="n", op="write", value=value))
        active, value, out, _ = self.exchange(ENABLE, write(str(-2**63)), write(str(2**63)), DISABLE, script=entry)
        self.assertEqual(active["result"]["settings"]["fields"][0]["default"], str(2**63-1))
        self.assertEqual(value["result"]["value"], str(-2**63))
        self.assertFalse(out["ok"])

    def test_private_notes_isolation_restart_and_stale_draft(self):
        a, b = self.context("甲"), self.context("乙")
        note = "第一行\n🔎 第二行" * 5000
        revision = sha256(note.encode()).hexdigest()
        _, empty, saved, stale, other, _ = self.exchange(
            ENABLE, request(a, "read"), request(a, "save", note=note, revision=None),
            request(a, "save", note="冲突", revision=None), request(b, "read"), DISABLE)
        self.assertEqual(empty["result"]["sessions"], ["测试会话"])
        self.assertEqual(empty["result"]["file_count"], 7)
        self.assertEqual(saved["result"]["revision"], revision)
        self.assertIn("草稿", stale["error"])
        self.assertIsNone(other["result"]["revision"])
        self.assertFalse((Path(b["plugin_path"]) / "note.txt").exists())
        _, reopened, _, _ = self.exchange(
            ENABLE, request(a, "read"), request(a, "save", note="已更新", revision=revision), DISABLE)
        self.assertEqual(reopened["result"]["note"], note)
        self.assertEqual((Path(a["plugin_path"]) / "note.txt").read_bytes(), "已更新".encode())

    def test_global_scope_and_invalid_file(self):
        ctx, global_scope = self.context(), self.context("")
        path = Path(ctx["plugin_path"]) / "note.txt"
        path.write_bytes(b"\xff")
        _, read, write, click, invalid, _ = self.exchange(
            ENABLE, request(global_scope, "read"), request(global_scope, "save", note="X", revision=None),
            command(global_scope, "menu"), request(ctx, "save", note="X", revision=None), DISABLE)
        for response in (read, write, click, invalid):
            self.assertFalse(response["ok"])
        self.assertEqual(path.read_bytes(), b"\xff")
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertFalse((self.base / "note.txt").exists())

    def test_lookup_and_snapshot_lifetime(self):
        ctx = self.context()
        row = dict(ctx["plugins"][0], name="同名", exists=False, state="disabled")
        ctx["plugins"].extend([dict(row, id="a"), dict(row, id="b"), dict(row, id="c", name="a")])
        _, lookup, ambiguous, global_scope, _ = self.exchange(
            ENABLE, request(ctx, "lookup"), request(ctx, "ambiguous"),
            request(self.context(""), "global"), DISABLE, script="""
from arcane import Plugin
plugin = Plugin()
@plugin.method("lookup")
def lookup(ctx, args):
    other = ctx.plugin("a")
    assert ctx.get_project_path() == ctx.project_path
    assert ctx.get_plugin_path() == ctx.get_plugin_path("概览") == ctx.plugin_path
    assert ctx.get_package_path() == ctx.get_package_path(ctx.plugin_id) == ctx.package_path
    return [ctx.plugin_exists("a"), other.id, other.exists, ctx.plugin_exists("absent"),
            ctx.plugin("概览").author, ctx.plugin("概览").category, ctx.plugin("概览").runtime,
            ctx.package_path != ctx.plugin_path, ctx.system("arcane.plugins")["enabled_count"]]
@plugin.method("ambiguous")
def ambiguous(ctx, args):
    return ctx.plugin_exists("同名")
@plugin.method("global")
def scope(ctx, args):
    return [ctx.project_path is None, ctx.plugin_path is None, ctx.subsystems]
""")
        self.assertEqual(lookup["result"], [True, "a", False, False, "作者", "示例", "python", True, 1])
        self.assertIn("同名", ambiguous["error"])
        self.assertEqual(global_scope["result"], [True, True, {}])

    def test_stdout_cleanup_errors_and_recovery(self):
        ctx = self.context()
        (self.base / "helper.py").write_text("answer = 42", encoding="utf-8")
        messages = [request(ctx, method) for method in ("unknown", "private", "huge", "nonfinite", "read")]
        replies = self.exchange(ENABLE, ENABLE, *messages, DISABLE, script="""
from arcane import Plugin
import os, helper
print("ordinary print")
os.write(1, b"native print")
plugin = Plugin()
@plugin.on_disable
def stop():
    with open("cleanup", "a") as f:
        f.write("1")
@plugin.method("private")
def private(ctx, args):
    raise ValueError("should not reach host")
@plugin.method("huge")
def huge(ctx, args):
    return "x" * (4 * 1024 * 1024)
@plugin.method("nonfinite")
def nonfinite(ctx, args):
    return float("nan")
@plugin.method("read")
def read(ctx, args):
    return helper.answer
""")
        self.assertTrue(replies[0]["ok"])
        self.assertEqual(len(replies[4]["result"]), 4*1024*1024)
        for reply in replies[1:4]+replies[5:-2]:
            self.assertFalse(reply["ok"])
            self.assertNotIn("should not reach host", reply["error"])
        self.assertEqual(replies[-2]["result"], 42)
        self.assertEqual((self.base / "cleanup").read_text(), "1")

    def test_bad_declarations_and_invalid_requests(self):
        for body in ('plugin.view("a", "页", "<p>")\nplugin.view("a", "页", "<p>")',
                     'plugin.tool("BadName", description="bad")(lambda a,b: None)',
                     'plugin.tool("x", description="x")(lambda a,b: None)\n' * 2,
                     'plugin.tool("x", description="x")(lambda a: None)',
                     '@plugin.method("a")\nasync def bad(ctx, args): pass'):
            failed, = self.exchange(ENABLE, script="from arcane import Plugin\nplugin = Plugin()\n" + body)
            self.assertFalse(failed["ok"])
        ctx = self.context()
        before, _, foreign, mixed, missing, _ = self.exchange(
            request(ctx, "read"), ENABLE, request(dict(ctx, plugin_id="other"), "read"),
            request(ctx, ID + ".menu"), command(ctx, "read"), DISABLE)
        for reply in (before, foreign, mixed, missing):
            self.assertFalse(reply["ok"])


if __name__ == "__main__":
    unittest.main()
