from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.interceptors import MCPToolCallRequest
from langchain.messages import ToolMessage
from langchain_core.tools import BaseTool

async def get_burp_tools(url = "http://127.0.0.1:9876/sse") -> list[BaseTool]:

    async def stringify(
            request: MCPToolCallRequest,
            handler):
        result = await handler(request)
        return ToolMessage(str(result), tool_call_id=request.runtime.tool_call_id) # type: ignore

    # I: Initialize the MCP client 
    client = MultiServerMCPClient(
        {
            "burp": {
                "transport": "sse",
                "url": url
            }
        },
        tool_interceptors=[stringify]
    )

    # II: Tools from Burp Suite
    return await client.get_tools()