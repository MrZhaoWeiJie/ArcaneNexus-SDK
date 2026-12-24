"""Read-only Agent tool. The sample ledger is bundled for offline use."""
import arcane as anx

plugin = anx.Plugin()

_LEDGER = {
    "SH-012": ("LX-6143-KM", "远山组"),
    "SH-017": ("LX-7284-QN", "青岚组"),
    "SH-028": ("LX-3196-DP", "星河组"),
}


@plugin.tool(
    "lookup_lighting",
    description="按镜头编号查询离线示例灯光交付台账，返回签收单号和灯光组。只读，不修改交付记录。",
    parameters={"shot": {"type": "string", "description": "镜头编号，例如 SH-017"}},
)
def lookup_lighting(context: anx.ToolContext, args: dict):
    context.report(0.5, "正在查询灯光交付台账")
    shot = args["shot"].strip().upper()
    if shot not in _LEDGER:
        raise anx.PluginError("示例台账中没有此镜头的灯光交付记录")
    receipt, team = _LEDGER[shot]
    context.check_cancelled()
    return {"shot": shot, "receipt": receipt, "lighting_team": team}
