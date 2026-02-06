"""
MCP Client - Connects to server and uses AI to call tools
"""

import asyncio
import json
import os
from contextlib import AsyncExitStack
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from groq import Groq

load_dotenv()

async def main():
    # Step 1: Setup API client
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("❌ Error: GROQ_API_KEY not found. Add it to .env file")
        return
    
    groq = Groq(api_key=api_key)
    print("🚀 MCP Demo Starting...\n")
    
    # Step 2: Connect to MCP server
    server_params = StdioServerParameters(command="python", args=["server.py"])
    
    async with AsyncExitStack() as stack:
        transport = await stack.enter_async_context(stdio_client(server_params))
        session = await stack.enter_async_context(ClientSession(transport[0], transport[1]))
        await session.initialize()
        print("✅ Connected to MCP Server")
        
        # Step 3: Discover available tools
        tools = await session.list_tools()
        print(f"📋 Found {len(tools.tools)} tool(s): {[t.name for t in tools.tools]}\n")
        
        # Convert tools to Groq format
        groq_tools = [{
            "type": "function",
            "function": {"name": t.name, "description": t.description, "parameters": t.inputSchema}
        } for t in tools.tools]
        
        # Step 4: Ask AI a question
        question = "What is 156 multiplied by 27?"
        print(f"💬 Question: {question}\n")
        
        response = groq.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "Use the calculator tool for math."},
                {"role": "user", "content": question}
            ],
            tools=groq_tools,
            tool_choice="auto"
        )
        
        # Step 5: Execute tool if AI wants to use it
        msg = response.choices[0].message
        
        if msg.tool_calls:
            tool_call = msg.tool_calls[0]
            tool_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)
            
            print(f"🔧 AI wants to use: {tool_name}")
            print(f"   Arguments: {tool_args}\n")
            
            # Call the tool via MCP
            result = await session.call_tool(tool_name, tool_args)
            print(f"✨ Result: {result.content[0].text}\n")
            
            # Step 6: Get final answer from AI
            final = groq.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": None, "tool_calls": [
                        {"id": tool_call.id, "type": "function", 
                         "function": {"name": tool_name, "arguments": tool_call.function.arguments}}
                    ]},
                    {"role": "tool", "tool_call_id": tool_call.id, "content": result.content[0].text}
                ]
            )
            print(f"🎯 Answer: {final.choices[0].message.content}")
        else:
            print(f"💡 Answer: {msg.content}")
    
    print("\n✅ Demo Complete!")


if __name__ == "__main__":
    asyncio.run(main())
