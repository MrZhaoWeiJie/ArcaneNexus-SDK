"""Exercise the actual isolated worker through a duplex UTF-8 pipe."""
import json
import time
from pathlib import Path
from queue import Queue
import subprocess
import sys
import tempfile
import threading
import unittest


RUNNER = Path(__file__).resolve().parents[1] / "Python/runner.py"
ENTRY = '''
from pathlib import Path
import threading
import time
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("tab", "示例", "index.html")
go = threading.Event()

@plugin.method("send")
def send(ctx: anx.Context, args):
    ctx.emit("change", args)
    return "ok"

@plugin.method("go")
def release(ctx, args):
    go.set()
    return args.get("reply")

@plugin.command("open", "打开")
def menu(ctx, args):
    ctx.emit("no.page")

@plugin.task("scan")
def scan(ctx: anx.Context, args, task: anx.Task):
    task.report(0, "开始")
    task.emit("item", args)
    ctx.emit("path", ctx.get_project_path().name)
    task.report(1, "完成")
    return {"answer": 42, "id": task.id}

@plugin.task("wait")
def wait(ctx, args, task):
    task.report(0, "waiting")
    try:
        while not go.wait(.01):
            task.check_cancelled()
        return args.get("reply", "done")
    finally:
        if task.cancelled:
            Path(task.id).touch()

@plugin.task("fail")
def fail(ctx, args, task):
    mode = args["mode"]
    if mode == "huge": return "x" * 65537
    if mode == "long":
        task.report(.2, "释"*513)
        task.emit("事"*257, "稿"*30000)
        raise anx.PluginError("错"*2049)
    if mode == "bad": task.report(1.01)
    if mode == "nan": task.report(float("nan"))
    if mode == "private": raise ValueError("sensitive")
    if mode == "name": task.emit("")
    if mode == "flood":
        for n in range(33): task.emit("tick", n)
    raise anx.PluginError("操作失败")

@plugin.method("blocked")
def blocked(ctx, args):
    while not Path("release").exists():
        time.sleep(.01)
    return args

@plugin.task("committed")
def committed(ctx, args, task):
    task.committed({"file": "a"})
    while not task.cancelled:
        time.sleep(.01)
    return "written"

@plugin.task("stuck")
def stuck(ctx, args, task):
    task.report(.25)
    while not Path("release").exists(): time.sleep(.01)

@plugin.on_disable
def cleanup():
    Path("cleanup").touch()
'''


class PythonTasks(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="Arcane 任务 ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        (self.root / "arcane.py").write_text("raise RuntimeError('shadow')", encoding="utf-8")
        (self.root / "index.html").write_text("<p>示例</p>", encoding="utf-8")
        entry = self.root / "main.py"
        entry.write_text(ENTRY, encoding="utf-8")
        self.worker = subprocess.Popen([sys.executable, "-I", "-u", "-B", str(RUNNER), str(entry)],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, cwd=self.root)
        self.addCleanup(self.stop)
        self.inbox = Queue()
        self.reader = threading.Thread(target=self.pump, daemon=True)
        self.reader.start()
        self.send("enable", id="test.tasks")
        self.assertIn("示例", self.receive()["result"]["views"][0]["html"])

    def pump(self):
        for line in self.worker.stdout:
            self.inbox.put(line)
        self.inbox.put(None)

    def stop(self):
        self.worker.stdin.close()
        try:
            self.worker.wait(timeout=4)
        except subprocess.TimeoutExpired:
            self.worker.kill()
            self.worker.wait()
            self.fail("worker failed to exit")
        finally:
            self.reader.join(timeout=1)
            self.worker.stdout.close()
        self.assertEqual(self.worker.returncode, 0)
        self.assertIsNone(self.inbox.get(timeout=1), "unexpected event or duplicate reply")

    def send(self, op, channel="a", **fields):
        packet = {"op": op, **fields}
        if channel is not None:
            packet["channel"] = channel
        if op in ("start", "call", "command"):
            packet["context"] = {
                "plugin_id": "test.tasks", "scope": "project", "instance": "tab.1", "plugins": [],
                "project": {"id": "project", "name": "项目"}, "project_path": str(self.root),
                "plugin_path": str(self.root), "package_path": str(self.root),
                "systems": {}, "subsystems": {},
            }
        self.worker.stdin.write(json.dumps(packet).encode() + b"\n")
        self.worker.stdin.flush()

    def receive(self):
        line = self.inbox.get(timeout=4)
        self.assertIsNotNone(line, "protocol pipe closed")
        return json.loads(line)

    def start(self, method, channel="a", **args):
        self.send("start", channel, method=method, args=args)
        reply = self.receive()
        self.assertTrue(reply.get("ok"), reply)
        return reply["result"]["id"]

    def test_start_before_events_and_ordinary_emission(self):
        self.send("call", method="send", args={"text": "你好"})
        self.assertEqual(self.receive(), {"event": "message", "channel": "a",
                                          "data": {"name": "change", "data": {"text": "你好"}}})
        self.assertEqual(self.receive()["result"], "ok")
        self.send("command", None, method="test.tasks.open")
        self.assertFalse(self.receive()["ok"])
        task = self.start("scan", "b", num=5)
        events = [self.receive() for _ in range(5)]
        self.assertTrue(all(e["channel"] == "b" and e["task"] == task for e in events))
        self.assertEqual([e["event"] for e in events], ["progress", "message", "message", "progress", "complete"])
        self.assertEqual(events[1]["data"], {"name": "item", "data": {"num": 5}})
        self.assertEqual(events[2]["data"]["data"], self.root.name)
        self.assertEqual(events[4]["data"], {"answer": 42, "id": task})

    def test_cancel_and_close_are_channel_local(self):
        ids = []
        for channel in ("a", "a", "b", "c"):
            ids.append(self.start("wait", channel))
            self.assertEqual(self.receive()["event"], "progress")
        ids.append(self.start("wait"))
        self.assertEqual(self.receive()["event"], "progress")
        self.send("cancel", "a", task=ids[2])
        self.assertFalse(self.receive()["ok"])
        self.send("cancel", "b", task=ids[2])
        responses = [self.receive(), self.receive()]
        self.assertIn({"ok": True, "result": None}, responses)
        self.assertIn({"event": "cancelled", "channel": "b", "task": ids[2], "data": None}, responses)
        self.send("close", "a")
        self.assertTrue(self.receive()["ok"])
        self.send("cancel", "a", task=ids[0])
        self.assertFalse(self.receive()["ok"])
        self.send("call", "c", method="go")
        responses = [self.receive(), self.receive()]
        self.assertIn({"ok": True, "result": None}, responses)
        self.assertIn({"event": "complete", "channel": "c", "task": ids[3], "data": "done"}, responses)
        self.send("disable")
        self.assertTrue(self.receive()["ok"])
        for task in ids[:3]:
            self.assertTrue((self.root / task).exists())
        self.assertTrue((self.root / "cleanup").exists())

    def test_concurrent_replies_preserve_frame_boundaries(self):
        expected = {}
        for channel in ("甲", "乙", "丙", "丁"):
            text = channel * 20000
            task = self.start("wait", channel, reply=text)
            self.assertEqual(self.receive()["task"], task)
            expected[task] = (channel, text)
        self.send("call", method="go", args={"reply": "主" * 30000})
        results = [self.receive() for _ in range(5)]
        results.remove({"ok": True, "result": "主" * 30000})
        self.assertTrue(all(e["event"] == "complete" for e in results))
        self.assertEqual({e["task"]: (e["channel"], e["data"]) for e in results}, expected)

    def test_invalid_task_and_error_recovery(self):
        for method, channel in (("scan", None), ("missing", "a")):
            self.send("start", channel, method=method)
            self.assertFalse(self.receive()["ok"])
        for mode in ("bad", "nan", "private", "name", "public"):
            task = self.start("fail", mode=mode)
            event = self.receive()
            self.assertEqual(event["task"], task)
            self.assertEqual(event["event"], "error")
            self.assertNotIn("sensitive", event["data"])
        self.assertEqual(event["data"], "操作失败")
        self.start("fail", mode="huge")
        self.assertEqual(len(self.receive()["data"]), 65537)
        self.start("fail", channel="页"*257, mode="long")
        self.assertEqual(self.receive()["data"]["message"], "释"*513)
        self.assertEqual(self.receive()["data"], {"name":"事"*257,"data":"稿"*30000})
        self.assertEqual(self.receive()["data"], "错"*2049)
        self.start("fail", mode="flood")
        for number in range(33):
            self.assertEqual(self.receive()["data"]["data"], number)
        self.assertEqual("操作失败", self.receive()["data"])

    def test_many_waiters_cancel_one_before_shutdown(self):
        # _ready is released only after the ID reaches the host. A worker
        # waiting for the gate must not block admissions to the other channels.
        for n in range(41):
            self.send("start", channel=str(n), rid=str(n), method="wait", args={})
        ids = {}
        while len(ids) < 41:
            event = self.receive()
            if "rid" in event:
                self.assertTrue(event["ok"])
                ids[event["rid"]] = event["result"]["id"]
        self.send("cancel", channel="40", task=ids["40"], rid="cancel")
        self.send("call", method="go", args={}, rid="release")
        done = {}
        while len(done) < len(ids):
            event = self.receive()
            if event.get("event") in ("complete","cancelled"):
                done[event["channel"]] = event["event"]
        self.assertEqual(done.pop("40"), "cancelled")
        self.assertEqual(set(done.values()), {"complete"})

    def test_shutdown_never_frees_state_under_stuck_task(self):
        self.start("stuck")
        self.assertEqual(self.receive()["event"], "progress")
        self.send("disable")
        time.sleep(.1)
        self.assertFalse((self.root / "cleanup").exists())
        (self.root / "release").touch()
        self.assertTrue(self.receive()["ok"])
        self.assertTrue((self.root / "cleanup").exists())

    def test_control_passes_blocked_method(self):
        self.send("call", rid="slow", method="blocked", args={"input": "中"*1500000})
        try:
            task = self.start("committed")
            self.assertEqual(self.receive()["event"], "committed")
            self.send("cancel", rid="cancel", task=task)
            events = [self.receive(), self.receive()]
            self.assertIn({"ok":True,"rid":"cancel","result":None},events)
            self.assertIn({"event":"complete","channel":"a","task":task,"data":"written"},events)
        finally:
            (self.root / "release").touch()
        answer = self.receive()
        self.assertEqual(answer["rid"], "slow")
        self.assertEqual(answer["result"]["input"], "中"*1500000)


class Backpressure(unittest.TestCase):
    def test_slow_receiver_does_not_lock_cancellation(self):
        from types import SimpleNamespace
        sys.path.insert(0, str(RUNNER.parent))
        try:
            from arcane.tasks import TaskGroup
        finally:
            sys.path.pop(0)
        blocked, resume = threading.Event(), threading.Event()
        sent = []

        class Pipe:
            def write(self, frame):
                if not blocked.is_set():
                    blocked.set()
                    if not resume.wait(5):
                        raise AssertionError("fixture did not release output")
                sent.append(json.loads(frame))

            def flush(self):
                pass

        group = TaskGroup(Pipe())
        def run(ctx, args, task):
            task.report(.5, "pending")
            task.check_cancelled()

        task = group.start("page", run, SimpleNamespace(), {})
        finished = group._active[task.id][1]
        task._ready.set()
        try:
            self.assertTrue(blocked.wait(5))
            group.cancel("page", task.id)
            self.assertTrue(task.cancelled)
            self.assertFalse(resume.is_set())
        finally:
            resume.set()
            try:
                finished.result(timeout=5)
            finally:
                group.shutdown()
        self.assertEqual([frame["event"] for frame in sent], ["progress", "cancelled"])


if __name__ == "__main__":
    unittest.main()
