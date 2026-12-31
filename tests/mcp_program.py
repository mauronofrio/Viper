"""mcp: a server with tools, resources and prompts, and its client; for test_packages.py."""
import anyio
from pydantic import BaseModel
from mcp.client.client import Client
from mcp.server.mcpserver import MCPServer, Context

server = MCPServer("demo", instructions="A demo")


class Point(BaseModel):
    x: int
    y: float = 1.5


@server.tool()
def add(a: int, b: int = 2) -> int:
    """Add two numbers."""
    return a + b


@server.tool(title="Move")
async def move(p: Point, names: list[str] | None = None) -> Point:
    """Moves a point."""
    return Point(x=p.x + 1, y=p.y)


@server.tool()
def fail(why: str) -> str:
    raise ValueError(why)


@server.tool()
async def log(ctx: Context) -> str:
    await ctx.report_progress(1, 2, "half")
    return "done"


@server.resource("config://app")
def config() -> str:
    return "the configuration"


@server.resource("users://{name}/profile")
def profile(name: str) -> dict:
    return {"name": name}


@server.prompt()
def review(code: str) -> str:
    """Review the code."""
    return f"Please review: {code}"


async def main():
    async with Client(server) as c:
        print(c.server_info.name)
        tools = await c.list_tools()
        for t in tools.tools:
            print(t.model_dump_json(exclude_none=True))
        for name, args in (("add", {"a": 1}), ("add", {"a": "x"}), ("move", {"p": {"x": 1}}), ("move", {"p": {"y": 1}}), ("fail", {"why": "no"}), ("log", {}), ("none", {})):
            try:
                r = await c.call_tool(name, args)
                print(name, r.model_dump_json(exclude_none=True))
            except Exception as e:
                print(name, type(e).__name__, e)
        print((await c.list_resources()).model_dump_json(exclude_none=True))
        print((await c.list_resource_templates()).model_dump_json(exclude_none=True))
        for uri in ("config://app", "users://ann/profile", "x://y"):
            try:
                print((await c.read_resource(uri)).model_dump_json(exclude_none=True))
            except Exception as e:
                print(uri, type(e).__name__, e)
        print((await c.list_prompts()).model_dump_json(exclude_none=True))
        print((await c.get_prompt("review", {"code": "x = 1"})).model_dump_json(exclude_none=True))


anyio.run(main)
