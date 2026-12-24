"""Local stdio example for the official MCP Python SDK (tested with mcp 1.30.0)."""

import argparse
import ctypes
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field


service = FastMCP("Shot delivery")


class FrameRange(BaseModel):
    inclusive: bool = Field(title="是否包含最后一帧？")


class CheckResult(BaseModel):
    start: int
    end: int
    end_inclusive: bool
    frame_count: int
    rule_confirmed: bool


def count_frames(start: int, end: int, inclusive: bool) -> int:
    return end - start + int(inclusive)


def load_counter(path: Path):
    # Only the operator can choose a trusted library at startup. Its path
    # never comes from the model, a project document or an MCP parameter.
    if not path.is_absolute() or path.suffix.lower() != ".dll":
        raise ValueError("请明确指定自己编译的 ShotCount.dll 的绝对路径")
    count = ctypes.CDLL(str(path.resolve(strict=True))).shot_count
    count.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    count.restype = ctypes.c_int64
    return count


# A cold directory may show only a short description. Lead with the user's
# task and distinguish computing a range from checking actual image files.
@service.tool(title="检查镜头交付帧数",
              annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
async def inspect_shot(
    start: Annotated[int, Field(ge=-(2**31), lt=2**31, description="起始帧号，计入总数，例如 1001")],
    end: Annotated[int, Field(ge=-(2**31), lt=2**31, description="结束帧号，须大于或等于 start，例如 1024")],
    ctx: Context,
) -> CheckResult:
    """核对镜头交付帧数（frame count）。按起止帧号询问用户是否计入尾帧，返回规则和总帧数。只做计算，不检查缺帧或读写素材。"""
    if start > end:
        raise ValueError("起始帧不能晚于结束帧")
    await ctx.report_progress(1, 2, "已核对帧范围")
    answer = await ctx.elicit(message=f"第 {start} 到 {end} 帧的交付范围", schema=FrameRange)
    if answer.action != "accept" or answer.data is None:
        raise ValueError("未确认尾帧规则，未计算帧数")
    count = count_frames(start, end, answer.data.inclusive)
    if count < 0:
        raise ValueError("帧数计算失败")
    await ctx.report_progress(2, 2, "帧数核对完成")
    return CheckResult(
        start=start,
        end=end,
        end_inclusive=answer.data.inclusive,
        frame_count=count,
        rule_confirmed=True,
    )


@service.resource("shot://delivery/guide")
def guide() -> str:
    """交付帧数示例。"""
    return "第 1001 到 1024 帧，含尾帧为 24 帧，不含尾帧为 23 帧。"


@service.prompt()
def review(shot: str) -> str:
    """准备单个镜头的复核要求。"""
    return f"核对{shot}的起止帧和交付帧数，列出计算使用的尾帧规则。"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", type=Path, help="可选，仅指定自己编译的 ShotCount.dll 绝对路径")
    args = parser.parse_args()
    if args.native is not None:
        count_frames = load_counter(args.native)
    service.run(transport="stdio")
