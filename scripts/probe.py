"""List a server's tools, or call one tool on one file and print the raw reply.
  list:  uv run python scripts/probe.py <command> <args...>
  call:  uv run python scripts/probe.py --call <tool> <key> <file.xml> <command> <args...>
"""
import asyncio, base64, json, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(argv):
    call = argv[0] == "--call"
    if call:
        tool, key, path, cmd = argv[1], argv[2], argv[3], argv[4:]
    else:
        cmd = argv
    params = StdioServerParameters(command=cmd[0], args=cmd[1:])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            if not call:
                for t in (await s.list_tools()).tools:
                    print(f"TOOL {t.name}")
                    print("  arguments:", json.dumps(t.input_schema.get("properties", {}), indent=2)[:1500])
                return
            xml = open(path, "rb").read()
            value = base64.b64encode(xml).decode() if "base64" in key else xml.decode()
            res = await s.call_tool(tool, {key: value})
            print(json.dumps(res.model_dump(mode="json"), indent=2, ensure_ascii=False)[:3000])

asyncio.run(main(sys.argv[1:]))
