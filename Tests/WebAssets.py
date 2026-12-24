"""Exercise the installed SDK's offline view declaration without a WebView."""
from base64 import b64encode
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Python"))
from arcane import Plugin, PluginError
from arcane.web import load_web_document


class WebAssets(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="Arcane 页面 ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.web = self.root / "Web"
        self.web.mkdir()
        self.entry = self.web / "index.html"

    def load(self, html):
        self.entry.write_text(html, encoding="utf-8")
        return load_web_document(self.entry)

    def test_registration_and_local_assets(self):
        css = self.web / "style"
        css.mkdir()
        (css / "图 标.svg").write_bytes(b"<svg></svg>")
        (css / "app.css").write_text(
            """/* url(absent.png) */ .logo {background: URL( '图 标.svg' )}
               i {clip-path:url(#id)} b::after {content:"url(string)"}""", encoding="utf-8-sig")
        (self.web / "app.js").write_text("init('中文')", encoding="utf-8-sig")
        (self.web / "logo.png").write_bytes(b"PNG")
        self.entry.write_text("""<!doctype html><html><head>
            <link rel="stylesheet" href="./style/app.css" media="screen">
            <link rel="icon" href="logo.png">
            <script src="app.js" defer></script></head>
            <body><img alt="&lt;图&gt;" src="./logo.png" />
            <p style="background:url(logo.png)">A &amp; B &#42;</p>
            <script>let markup = '<img src="ignored.png">';</script>
            <a href="#id">local</a><!-- <img src="missing.png"> --></body></html>""",
                              encoding="utf-8-sig")
        plugin = Plugin()
        plugin.view_file("overview", "概览", self.entry, project_only=True,
                         queries=["resource.files"], events=["workspace.changed"])
        view, = plugin._enable("studio.demo")["views"]
        self.assertEqual(view["id"], "studio.demo.overview")
        self.assertTrue(view["projectOnly"])
        self.assertEqual(view["queries"], ["resource.files"])
        self.assertEqual(view["events"], ["workspace.changed"])
        doc = view["html"]
        self.assertEqual(doc.count("data:image/png;base64,UE5H"), 3)
        self.assertIn("data:image/svg+xml;base64," + b64encode(b"<svg></svg>").decode(), doc)
        self.assertIn('<style media="screen">', doc)
        self.assertIn("url(#id)", doc)
        self.assertIn("/* url(absent.png) */", doc)
        self.assertIn('content:"url(string)"', doc)
        self.assertIn("A &amp; B &#42;", doc)
        self.assertIn('alt="&lt;图&gt;"', doc)
        self.assertIn("let markup", doc)
        self.assertIn("<script>init('中文')</script></body>", doc)
        self.assertNotIn("\ufeff", doc)
        self.assertNotIn('src="app.js"', doc)
        self.assertNotIn(str(self.root), doc)

    def test_relative_entry_and_script_order(self):
        (self.web / "first.js").write_text("one()", encoding="utf-8")
        (self.web / "second.js").write_text("two()", encoding="utf-8")
        expected = self.load('<script defer src="first.js"></script><script src="second.js"></script>')
        self.assertEqual(expected, "<script>two()</script><script>one()</script>")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        self.assertEqual(load_web_document(Path("Web/index.html")), expected)

    def test_forbidden_paths_and_external_urls(self):
        (self.root / "outside.png").write_bytes(b"private")
        for ref in ("../outside.png", "&#46;./outside.png", "x/../../outside.png",
                    r"..\outside.png", "%2e%2e/outside.png", "/outside.png", "//example.com/a.png",
                    "https://example.com/logo.png", "file:///secret.png", "data:image/png;base64,QQ==",
                    "C:/x.png", "C:x.png", r"\\host\share\x.png", "dir/NUL.png", "x.png:stream.png",
                    "a.png?cache=1", "a.png#section", "unknown.jpg", "index.html"):
            with self.subTest(ref=ref), self.assertRaises(PluginError):
                self.load(f'<img src="{ref}">')
        with self.assertRaises(PluginError):
            load_web_document(self.web / ".." / "Web" / "index.html")

    def test_reject_ambiguous_or_unsupported_markup(self):
        (self.web / "file.js").write_text("ok()", encoding="utf-8")
        for html in ('<img src="x" src="y">', '<img srcset="x.png 2x">', '<iframe></iframe>',
                     '<base href="/">', '<a href="https://example.com">', '<script type="module"></script>',
                     '<script async src="file.js"></script>', '<script src="file.js">x()</script>',
                     '<script src="file.js" />', '<script src="file.js">', '<style>p{}',
                     '<link rel="preload" href="file.js">', '<meta http-equiv="refresh" content="0">'):
            with self.subTest(html=html), self.assertRaises(PluginError):
                self.load(html)
        (self.web / "file.js").write_text('const value = "</ScRiPt><p>";', encoding="utf-8")
        with self.assertRaises(PluginError):
            self.load('<script src="file.js"></script>')
        (self.web / "file.js").write_bytes(b"\xff")
        with self.assertRaises(PluginError):
            self.load('<script src="file.js"></script>')

    def test_css_boundaries(self):
        for value in ('@import "remote.css";', "body{background:url(https://example.com/a.png)}",
                      'p{background:url("../secret.png")}', 'a{background:image-set("a.png" 1x)}',
                      r'body{background:u\72l("remote.png")}', 'p{background:url(abc}',
                      '@font-face{src:url("a.woff2")}', 'a{content:"</STYLE>"}'):
            with self.subTest(value=value), self.assertRaises(PluginError):
                (self.web / "app.css").write_text(value, encoding="utf-8")
                self.load('<link rel="stylesheet" href="app.css">')
        with self.assertRaises(PluginError):
            self.load("<style>p{background:url(/absolute.png)}</style>")
        with self.assertRaises(PluginError):
            self.load('<p style="background:url(../x.png)">')

    def test_large_page_and_repeated_assets(self):
        self.assertIn("字" * 180_000, self.load("字" * 180_000))
        (self.web / "img.png").write_bytes(b"x" * 400_000)
        self.assertGreater(len(self.load('<img src="img.png">' * 2)), 1024*1024)
        (self.web / "img.png").write_bytes(b"x")
        self.assertEqual(self.load('<img src="img.png">' * 129).count("data:image/png"),129)

    def test_hard_link(self):
        source = self.root / "outside.png"
        source.write_bytes(b"private")
        os.link(source, self.web / "link.png")
        with self.assertRaisesRegex(PluginError, "硬链接"):
            self.load('<img src="link.png">')

    def test_redirected_ancestor(self):
        target = self.root / "other"
        target.mkdir()
        (target / "other.png").write_bytes(b"private")
        (target / "index.html").write_text("<p>outside</p>", encoding="utf-8")
        link = self.web / "jump"
        if os.name == "nt":
            # A real junction needs no administrator rights or Developer Mode.
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
                            "-Path $env:ARCANE_TEST_LINK -Target $env:ARCANE_TEST_TARGET | Out-Null"],
                           env=dict(os.environ, ARCANE_TEST_LINK=str(link), ARCANE_TEST_TARGET=str(target)),
                           check=True, timeout=12)
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(PluginError, "重解析点"):
            self.load('<img src="jump/other.png">')
        with self.assertRaisesRegex(PluginError, "重解析点"):
            load_web_document(link / "index.html")


if __name__ == "__main__":
    unittest.main()
