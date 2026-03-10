from typing import Optional, Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import CallToolResult, TextContent, GetPromptResult, ReadResourceResult, Resource, TextResourceContents, BlobResourceContents, Prompt
from pydantic import AnyUrl


class MCPClient:
    """Handles MCP server connection and tool execution"""

    def __init__(self, mcp_server_url: str) -> None:
        self.mcp_server_url = mcp_server_url
        self.session: Optional[ClientSession] = None
        self._streams_context = None
        self._session_context = None

    async def __aenter__(self):
        self._streams_context = streamablehttp_client(self.mcp_server_url)
        read_stream, write_stream, _ = await self._streams_context.__aenter__()
        self._session_context = ClientSession(read_stream, write_stream)
        self.session = await self._session_context.__aenter__()
        init_result = await self.session.initialize()
        print(init_result)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._session_context is not None:
            await self._session_context.__aexit__(exc_type, exc_val, exc_tb)
        if self._streams_context is not None:
            await self._streams_context.__aexit__(exc_type, exc_val, exc_tb)

    async def get_tools(self) -> list[dict[str, Any]]:
        """Get available tools from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")
        tools_result = await self.session.list_tools()
        tools_list = tools_result.tools if hasattr(tools_result, "tools") else tools_result
        # DIAL/OpenAI format: type "function", function with name, description, parameters
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": getattr(t, "inputSchema", None) or {"type": "object", "properties": {}},
                },
            }
            for t in tools_list
        ]

    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]) -> Any:
        """Call a specific tool on the MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")
        tool_result: CallToolResult = await self.session.call_tool(tool_name, tool_args)
        content = tool_result.content[0]
        print(f"    ⚙️: {content}\n")
        if isinstance(content, TextContent):
            return content.text
        return content

    async def get_resources(self) -> list[Resource]:
        """Get available resources from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        try:
            result = await self.session.list_resources()
            return result.resources if hasattr(result, "resources") else result
        except Exception as e:
            print(f"Error listing resources: {e}")
            return []

    async def get_resource(self, uri: AnyUrl) -> str | bytes:
        """Get specific resource content"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        result: ReadResourceResult = await self.session.read_resource(uri)
        contents = result.contents if hasattr(result, "contents") else result
        content = contents[0]
        if isinstance(content, TextResourceContents):
            return content.text
        if isinstance(content, BlobResourceContents):
            return content.blob
        return content

    async def get_prompts(self) -> list[Prompt]:
        """Get available prompts from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        try:
            result = await self.session.list_prompts()
            return result.prompts if hasattr(result, "prompts") else result
        except Exception as e:
            print(f"Error listing prompts: {e}")
            return []

    async def get_prompt(self, name: str) -> str:
        """Get specific prompt content"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        prompt_result: GetPromptResult = await self.session.get_prompt(name)
        combined_content = ""
        messages = prompt_result.messages if hasattr(prompt_result, "messages") else getattr(prompt_result, "content", [])
        for message in messages:
            content = getattr(message, "content", None)
            if content is None:
                continue
            if isinstance(content, TextContent):
                combined_content += content.text + "\n"
            elif isinstance(content, str):
                combined_content += content + "\n"
        return combined_content
