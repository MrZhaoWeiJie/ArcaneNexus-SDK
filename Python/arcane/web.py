"""Bundle local assets referenced by a workbench Web document."""
from __future__ import annotations

from base64 import b64encode
from html import escape
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat

from .context import PluginError


_IMAGES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml",
    ".ico": "image/x-icon", ".avif": "image/avif",
}
_DEVICE = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³]) *(?:\.|$)", re.I)


def _component(name: str) -> None:
    if (not name or name.endswith((" ", ".")) or _DEVICE.match(name)
            or re.search(r'[\x00-\x1f<>:"/\\|?*]', name)):
        raise PluginError("页面文件名无效，禁止上级路径、设备名和特殊路径")


def _local(folder: Path, reference: str, extensions) -> Path:
    if not reference or reference != reference.strip() or any(c in reference for c in "%?#"):
        raise PluginError("静态资源需要普通相对路径，不支持编码、查询串或片段")
    parts = reference.split("/")
    for part in parts:
        if part != ".":
            _component(part)
    path = folder.joinpath(*parts)
    if path.suffix.lower() not in extensions:
        raise PluginError("该位置不支持此静态资源类型")
    return path


class _Assets:
    def read(self, path: Path) -> bytes:
        # Do not resolve first. Resolving can erase evidence of a junction,
        # symlink or other redirect in a parent of the selected entry.
        item = Path(path.anchor)
        for name in path.parts[1:]:
            _component(name)
            item /= name
            info = item.lstat()
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise PluginError("静态资源和上级目录不能包含链接或重解析点")
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise PluginError("静态资源必须是未被硬链接的普通文件")
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                raise PluginError("静态资源在读取期间已更换")
            return stream.read()

    def text(self, path: Path) -> str:
        text = self.read(path).decode("utf-8-sig")
        if "\x00" in text:
            raise PluginError("页面文本不能包含空字符")
        return text

    def image(self, folder: Path, reference: str) -> str:
        path = _local(folder, reference, _IMAGES)
        encoded = b64encode(self.read(path)).decode("ascii")
        return f"data:{_IMAGES[path.suffix.lower()]};base64,{encoded}"


# A deliberately small CSS subset. Skip strings and comments as units so
# content: "url(...)" is ordinary text. Do not attempt CSS escape decoding.
_TOKEN = re.compile(
    r'''/\*.*?\*/|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|'''
    r'''(?P<blocked>/\*|['"\\]|@import\b|\b(?:image-set|src)\s*\()|(?P<url>\burl\s*\()''',
    re.I | re.S,
)
_URL = re.compile(r'''\s*(?:"([^"\\]+)"|'([^'\\]+)'|([^\s()'"\\]+))\s*\)''')


def _css(text: str, folder: Path, assets: _Assets) -> str:
    if "</style" in text.lower():
        raise PluginError("样式内容包含 HTML 结束标签")
    pieces = []
    start = pos = 0
    while token := _TOKEN.search(text, pos):
        pos = token.end()
        if token.lastgroup == "blocked":
            raise PluginError("样式不支持 @import、image-set、转义路径或不完整的字符串")
        if token.lastgroup != "url":
            continue
        value = _URL.match(text, pos)
        if not value:
            raise PluginError("样式中的 url() 需要一个相对图片路径")
        path = next(item for item in value.groups() if item is not None)
        pos = value.end()
        if not path.startswith("#"):
            pieces.extend((text[start:token.start()], 'url("', assets.image(folder, path), '")'))
            start = pos
    return "".join(pieces) + text[start:]


def _tag(tag: str, attrs: dict) -> str:
    values = []
    for name, value in attrs.items():
        if not re.fullmatch(r"[\w:.-]+", name):
            raise PluginError("页面属性名无效")
        values.append(" " + name + ("" if value is None else f'="{escape(value, quote=True)}"'))
    return "<" + tag + "".join(values) + ">"


class _Document(HTMLParser):
    def __init__(self, folder: Path, assets: _Assets):
        super().__init__(convert_charrefs=False)
        self.folder = folder
        self.assets = assets
        self.parts = []
        self.deferred = []
        self.external_script = False
        self.raw = None

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if len(attrs) != len(pairs):
            raise PluginError("HTML 标签不能包含重名属性")
        if (tag in {"base", "embed", "iframe", "frame", "object"}
                or tag == "meta" and (attrs.get("http-equiv") or "").strip().lower() == "refresh"):
            raise PluginError("离线页面不支持嵌套文档、外部基址或自动跳转")
        if tag == "script" and (attrs.get("type") or "").lower().strip() in {"module", "importmap"}:
            raise PluginError("请将 JavaScript 模块预先打包为普通脚本")
        if tag in {"script", "style"}:
            self.raw = tag
        changes = False
        if "style" in attrs:
            attrs["style"] = _css(attrs["style"] or "", self.folder, self.assets)
            changes = True
        urls = attrs.keys() & {"src", "href", "xlink:href", "srcset", "imagesrcset", "srcdoc",
                               "poster", "action", "formaction", "background", "ping"}
        if tag == "script" and urls == {"src"}:
            if (attrs.get("type") or "").strip().lower() not in {"", "text/javascript", "application/javascript"}:
                raise PluginError("外部脚本只支持普通 JavaScript")
            if attrs.keys() & {"async", "integrity", "nomodule"}:
                raise PluginError("本地脚本不支持 async、integrity 或 nomodule")
            path = _local(self.folder, attrs.pop("src"), {".js"})
            code = self.assets.text(path)
            if "</script" in code.lower():
                raise PluginError("脚本内容包含 HTML 结束标签，请转义斜杠")
            output = self.deferred if "defer" in attrs else self.parts
            attrs.pop("defer", None)
            output.append(_tag("script", attrs) + code + "</script>")
            self.external_script = True
            return
        if tag == "link" and urls == {"href"}:
            rel = (attrs.get("rel") or "").strip().lower()
            if rel == "stylesheet":
                path = _local(self.folder, attrs.pop("href"), {".css"})
                attrs.pop("rel")
                if "integrity" in attrs:
                    raise PluginError("本地样式不支持 integrity")
                style = _css(self.assets.text(path), path.parent, self.assets)
                self.parts.append(_tag("style", attrs) + style + "</style>")
                return
            if rel not in {"icon", "shortcut icon"}:
                raise PluginError("link 只支持 stylesheet 和 icon")
            attrs["href"] = self.assets.image(self.folder, attrs["href"])
            changes = True
        elif tag == "img" and urls == {"src"}:
            attrs["src"] = self.assets.image(self.folder, attrs["src"])
            changes = True
        elif urls and not (urls <= {"href", "xlink:href"} and
                           all((attrs[key] or "").startswith("#") for key in urls)):
            raise PluginError("不支持该资源引用，请使用相对路径的脚本、样式、图片或图标")
        self.parts.append(_tag(tag, attrs) if changes else self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if tag in {"script", "style"}:
            raise PluginError("script 和 style 必须显式闭合")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == self.raw:
            self.raw = None
        if tag == "script" and self.external_script:
            self.external_script = False
            return
        if tag in {"body", "html"}:
            self.flush_scripts()
        self.parts.append(f"</{tag}>")

    def flush_scripts(self):
        self.parts.extend(self.deferred)
        self.deferred.clear()

    def handle_data(self, data):
        if self.external_script:
            if data.strip():
                raise PluginError("有 src 的脚本不能同时包含内联代码")
            return
        self.parts.append(_css(data, self.folder, self.assets) if self.raw == "style" else data)

    def handle_comment(self, data):
        self.parts.append(f"<!--{data}-->")

    def handle_decl(self, decl):
        self.parts.append(f"<!{decl}>")

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")


def load_web_document(path: Path) -> str:
    """Read a trusted HTML entry and inline local references below its directory.

    Run during plugin declaration. Never pass a path supplied by the page.
    Each reference is read and embedded, so repeated resources increase memory use.
    """
    try:
        path = Path(path)
        if (".." in path.parts or path.drive.startswith("\\\\") or path.suffix.lower() not in {".html", ".htm"}
                or (path.drive or path.root) and not path.is_absolute()):
            raise PluginError("视图入口需要本地 HTML 文件")
        path = path.absolute()
        assets = _Assets()
        document = _Document(path.parent, assets)
        document.feed(assets.text(path))
        document.close()
        if document.raw:
            raise PluginError("script 或 style 未闭合")
        document.flush_scripts()
        result = "".join(document.parts)
        if not result.strip():
            raise PluginError("内联资源后页面必须非空")
        return result
    except UnicodeError:
        raise PluginError("HTML、CSS 和 JavaScript 必须采用 UTF-8 编码") from None
    except (OSError, ValueError, TypeError, AssertionError):
        raise PluginError("无法读取静态页面，请检查入口、资源路径和 HTML 格式") from None
