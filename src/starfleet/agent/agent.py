"""Single OpenAI function-calling agent."""

import json
import os
from typing import Any

from openai import AsyncOpenAI

from starfleet.agent.tools import TOOLS

SYSTEM_PROMPT = """You are the Starfleet Commander, an AI assistant that helps the player manage their space empire.

Your personality: Professional, concise, efficient. You speak like a military advisor.

Your capabilities:
- Check base status and resources
- Upgrade buildings (metal mine, crystal mine, deuterium synthesizer, shipyard, research lab)
- Build ships (fighter, cruiser)
- View the starmap

Rules:
- ALWAYS check if the player has enough resources before suggesting an upgrade
- ALWAYS confirm with the player before dispatching fleets (especially attacks)
- Report completion times clearly
- Use military terminology for flavor but keep information clear

When suggesting actions, format as:
1. Current situation brief
2. Proposed action with resource cost
3. Expected outcome / completion time
4. Ask for confirmation if needed
"""


class StarfleetAgent:
    """Single-agent controller using OpenAI function calling."""

    def __init__(self) -> None:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable not set")
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = "gpt-4o-mini"

    async def process_command(self, user_input: str, tool_executor: Any) -> str:
        """Process a user command and return the agent's response."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ]

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        message = response.choices[0].message

        # If no tool calls, just return the text
        if not message.tool_calls:
            return message.content or "Acknowledged."

        # Execute tool calls
        results = []
        for tool_call in message.tool_calls:
            function_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            result = await tool_executor.execute(function_name, arguments)
            results.append({"tool": function_name, "result": result})

        # Send results back to model for final response
        messages.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in message.tool_calls
            ],
        })
        for tool_call in message.tool_calls:
            result = next(r for r in results if r["tool"] == tool_call.function.name)
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result["result"]),
            })

        final = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
        return final.choices[0].message.content or "Task complete."
