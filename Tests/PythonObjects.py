"""Exercise public objects using the shipped Python worker with real binary pipes."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Python"))
from arcane import ApplicationError, Frame, Plugin, PluginError, app
from arcane.objects import bind, packet, read_packet


class Encoding(unittest.TestCase):
    def test_pixels(self):
        for alpha, padding in [(255, b""), (254, b""), (0, b""), (255, b"\x10\x11")]:
            first = bytes([1, 2, 3, 255, 4, 5, 6, 255])
            other = bytes([7, 8, 9, 255, 10, 11, 12, alpha])
            image = Frame(2, 2, first + padding + other + padding, 8 + len(padding)).png()
            kind = image[25]
            self.assertIn(kind, (2, 6))
            raw = zlib.decompress(image.split(b"IDAT", 1)[1])
            rows = []
            for row in (first, other):
                if kind == 2:
                    self.assertEqual(row[3::4], b"\xff\xff")
                    row = row[0:3] + row[4:7]
                rows.append(b"\0" + row)
            self.assertEqual(raw, b"".join(rows))


class Objects(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.entry = Path(self.folder.name) / "main.py"
        self.entry.write_text((ROOT / "examples/StudioPalette/main.py").read_text(encoding="utf-8") + """
class Probe:
    @property
    def unsafe(self):
        raise RuntimeError('Getter executed')

    def echo(self, value):
        return value

    def invoke(self, value):
        from arcane import app
        return app.plugins['other'].double.apply(value)

plugin.publish('probe', Probe())
""", encoding="utf-8")
        self.start()
        self.addCleanup(self.stop)
        binding = bind(self.invoke)
        binding.__enter__()
        self.addCleanup(binding.__exit__, None, None, None)

    def start(self):
        self.child = subprocess.Popen([sys.executable, "-I", "-B", "-u", str(ROOT / "Python/runner.py"),
                                       str(self.entry)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.child.stdin.write(b'{"op":"enable","id":"sample"}\n')
        self.child.stdin.flush()
        self.description = read_packet(self.child.stdout)[0]["result"]["objects"]
        self.generation = getattr(self, "generation", 0) + 1

    def stop(self):
        child = self.child
        if child.poll() is None:
            child.stdin.write(b'{"op":"disable"}\n')
            child.stdin.flush()
            child.stdout.readline()
            self.assertEqual(child.wait(timeout=10), 0)
        child.stdin.close()
        child.stdout.close()

    def exchange(self, body, data):
        child = self.child
        child.stdin.writelines(packet(body, data))
        child.stdin.flush()
        return read_packet(child.stdout)

    def invoke(self, msg, data):
        if msg["op"] == "describe":
            return dict(self.description, generation=self.generation), b""
        if msg["generation"] != self.generation:
            raise ApplicationError("stale")
        answer, raw = self.exchange({"op": "object", "request": dict(msg, run="test")}, data)
        if not answer["ok"]:
            raise ApplicationError(answer["error"])
        return answer["result"], raw

    def test_metadata(self):
        plugin = app.plugins["sample"]
        self.assertIn("unsafe", dir(plugin.probe))
        self.assertIn("independent gains", plugin.palette.apply.__doc__)
        ast.parse(app.plugins.stubs("sample"))
        with self.assertRaisesRegex(ApplicationError, "Getter executed"):
            _ = plugin.probe.unsafe
        with self.assertRaises(AttributeError):
            _ = plugin.probe.other
        with self.assertRaises(ApplicationError):
            app.plugins.root("sample", "probe", version=2)
        p = Plugin()
        p.publish("root", type("C", (), {"ok": True})())
        with self.assertRaises(PluginError):
            p.publish("root", object())

    def test_reload(self):
        old = app.plugins["sample"].probe
        self.stop()
        self.entry.write_text(self.entry.read_text(encoding="utf-8").replace(
            "class Probe:", "class Probe:\n    def extra(self): return 42"), encoding="utf-8")
        self.start()
        self.assertEqual(app.plugins["sample"].probe.extra(), 42)
        with self.assertRaisesRegex(ApplicationError, "stale"):
            old.echo(1)

    def test_nested_and_events(self):
        palette = app.plugins["sample"].palette
        with palette.changed.subscribe() as event:
            palette.name = "Cool"
            self.assertEqual(event.poll(), ["Cool"])
            self.assertEqual(event.poll(), [])
        with self.assertRaises(ApplicationError):
            event.poll()
        palette.gains.red = 2.0
        frame = Frame(1, 1, b"\x7f\x11\x33\xff\x93", 5)
        result = palette.apply(frame)
        self.assertEqual(palette.sample(result, 0, 0), [254, 17, 51, 255])
        self.assertEqual(result.pixels[-1], 147)
        self.assertEqual(frame.pixels[0], 127)
        self.assertIsNone(self.invoke({"op": "finish", "generation": self.generation}, b"")[0])

    def test_large_values(self):
        echo = app.plugins["sample"].probe.echo
        for value in ("图" * 4194305, b"\x00\x01\n\xff" * (3840 * 2160), {"$bytes": [4, 5]}):
            self.assertEqual(echo(value), value)


if __name__ == "__main__":
    unittest.main()
