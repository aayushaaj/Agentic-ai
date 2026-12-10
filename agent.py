import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, ResultMessage

async def main():
    # Agentic loop: streams messages as Claude works
    async for message in query(
        prompt="Write unit tests for utils.py, run them, and fix any failures",
        options=ClaudeAgentOptions(
            allowed_tools=[],  # Auto-approve these tools
            permission_mode="dontAsk",  # Auto-approve file edits / AllowEdits
            setting_sources=[],
            max_budget_usd=0.50,
        ),
        # system_prompt= ""
    ):
        # Print human-readable output
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if hasattr(block, "text"):
                    print(block.text)  # Claude's reasoning
                elif hasattr(block, "name"):
                    print(f"Tool: {block.name}")  # Tool being called
        elif isinstance(message, ResultMessage):
            print(f"Done: {message.subtype}")  # Final result


asyncio.run(main())
