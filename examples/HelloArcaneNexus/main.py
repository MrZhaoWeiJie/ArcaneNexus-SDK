"""Hello ArcaneNexus. Register a view and expose its color conversion to the Agent."""
from pathlib import Path

import arcane as anx

plugin = anx.Plugin()
plugin.view_file("palette", "Hello ArcaneNexus", Path(__file__).parent / "Web" / "index.html",
                 project_only=True, launch={"description": "选择一个 RGB 色块，用批注讨论颜色"})
plugin.shortcut("palette", "next", "下一个色块", key="F8", category_label="Hello ArcaneNexus")


def color(rgb):
    if type(rgb) is not int or not 0 <= rgb <= 0xFFFFFF:
        raise anx.PluginError(plugin.language.text("example.hello.web.Invalid"))
    return {"rgb": rgb, "hex": f"#{rgb:06X}"}


@plugin.tool("color_hex", description="将 24 位 RGB 整数转换为 #RRGGBB，不读写项目文件。",
             parameters={"rgb": {"type": "integer", "minimum": 0, "maximum": 0xFFFFFF}})
def convert(context: anx.ToolContext, args: dict):
    context.check_cancelled()
    context.report(0, plugin.language.text("example.hello.web.Convert"))
    return color(args["rgb"])


@plugin.method("color")
def from_view(context: anx.Context, args: dict):
    return color(args["rgb"])
