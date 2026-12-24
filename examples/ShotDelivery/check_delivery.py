"""Check the same MCP tool over local stdio with Python or a trusted C++ backend."""
import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main():
    decisions = []
    answer = True

    async def confirm(ctx, params):
        assert "inclusive" in params.requestedSchema["properties"]
        decisions.append(answer)
        if answer is None:
            return types.ElicitResult(action="decline")
        return types.ElicitResult(action="accept", content={"inclusive": answer})

    script = Path(__file__).resolve().with_name("shot_service.py")
    launch = StdioServerParameters(command=sys.executable, args=["-I", "-B", str(script), *sys.argv[1:]])
    async with stdio_client(launch) as streams, ClientSession(*streams, elicitation_callback=confirm) as client:
        await client.initialize()
        # Find by intent in the actual published metadata, without a tool ID.
        tools = (await client.list_tools()).tools
        tool, = [t for t in tools if "交付帧数" in (t.description or "")]
        assert tool.annotations.readOnlyHint
        schema = tool.inputSchema
        assert set(schema["required"]) == {"start", "end"}
        for field in ("start", "end"):
            item = schema["properties"][field]
            assert item["type"] == "integer" and "帧号" in item["description"]
        for start, end, answer, expected in [(1001, 1024, True, 24), (1001, 1024, False, 23),
                                             (42, 42, True, 1), (-(2**31), 2**31-1, True, 2**32)]:
            result = await client.call_tool(tool.name, {"start": start, "end": end})
            assert not result.isError and result.structuredContent == {
                "start": start, "end": end, "end_inclusive": answer,
                "frame_count": expected, "rule_confirmed": True}
        answer = None
        cancelled = await client.call_tool(tool.name, {"start": 1, "end": 2})
        assert cancelled.isError and not cancelled.structuredContent
        for bad in ({"start": 2, "end": 1}, {"start": 1}, {"start": 0, "end": 2**31}):
            failed = await client.call_tool(tool.name, bad)
            assert failed.isError and not failed.structuredContent
        assert decisions == [True, False, True, True, None]
        print("PASS discovery, parameters, checked results, decline and invalid inputs")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), 30))
