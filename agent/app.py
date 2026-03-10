import asyncio
import os

from agent.mcp_client import MCPClient
from agent.dial_client import DialClient
from agent.models.message import Message, Role
from agent.prompts import SYSTEM_PROMPT


# https://remote.mcpservers.org/fetch/mcp
# Pay attention that `fetch` doesn't have resources and prompts

async def main():
    mcp_server_url = os.getenv("MCP_SERVER_URL", "http://localhost:8005/mcp")
    api_key = os.getenv("DIAL_API_KEY") or os.getenv("AZURE_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    endpoint = (
        os.getenv("DIAL_ENDPOINT")
        or os.getenv("AZURE_OPENAI_ENDPOINT")
        or os.getenv("OPENAI_API_ENDPOINT")
    )
    if not api_key:
        print("Set DIAL_API_KEY (or AZURE_OPENAI_API_KEY / OPENAI_API_KEY as fallback).")
        return
    # Default DIAL endpoint (EPAM lab); override with DIAL_ENDPOINT if needed
    if not endpoint:
        endpoint = "https://ai-proxy.lab.epam.com"

    async with MCPClient(mcp_server_url) as mcp_client:
        resources = await mcp_client.get_resources()
        print("Available MCP resources:", resources)

        tools = await mcp_client.get_tools()
        print("Available MCP tools:", [t.get("function", {}).get("name") for t in tools])

        dial_client = DialClient(api_key=api_key, endpoint=endpoint, tools=tools, mcp_client=mcp_client)

        messages: list[Message] = [
            Message(role=Role.SYSTEM, content=SYSTEM_PROMPT),
        ]

        prompts_list = await mcp_client.get_prompts()
        for prompt in prompts_list:
            prompt_name = getattr(prompt, "name", None)
            if not prompt_name:
                continue
            try:
                content = await mcp_client.get_prompt(prompt_name)
                if content:
                    messages.append(Message(role=Role.USER, content=content))
            except Exception as e:
                print(f"Could not load prompt {prompt_name}: {e}")

        print("Chat with the User Management Agent. Type 'quit' or 'exit' to leave.\n")
        while True:
            try:
                user_input = (await asyncio.to_thread(input, "You: ")).strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit"):
                print("Goodbye.")
                break
            messages.append(Message(role=Role.USER, content=user_input))
            ai_message = await dial_client.get_completion(messages)
            messages.append(ai_message)


if __name__ == "__main__":
    asyncio.run(main())
