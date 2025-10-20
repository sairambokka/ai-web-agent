"""
Simple LangChain Web Automation API

A FastAPI server using LangChain's built-in PlayWrightBrowserToolkit for web automation.
Alternative to agent_mcp.py - simpler setup without MCP server requirement.

Usage:
    python agent.py

    curl -X POST http://localhost:8000/query \
      -H "Content-Type: application/json" \
      -d '{"message": "Find wireless mouse prices on Amazon"}' \
      --no-buffer
"""

from langchain_community.agent_toolkits import PlayWrightBrowserToolkit
from playwright.async_api import async_playwright
from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import json

load_dotenv()

app = FastAPI()

class Query(BaseModel):
    message: str

@app.post("/query")
async def query(request: Query):
    async def stream():

        # Playwright initializations
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=browser)
        tools = toolkit.get_tools()

        # Tested with claude AI because it is better at agentic tasks compared to GPT
        llm = ChatAnthropic(model_name="claude-haiku-4-5-20251001", temperature=0)
        system_prompt = "You are a helpful web automation assistant. Use the available tools to navigate websites and extract information."

        agent = create_agent(model=llm, tools=tools, system_prompt=system_prompt)

        async for step in agent.astream(
            {"messages": [("user", request.message)]},
            stream_mode="values",
        ):
            message = step["messages"][-1]
            yield json.dumps({"content": str(message.content)}) + "\n"

        await browser.close()
        await playwright.stop()

    return StreamingResponse(stream(), media_type="application/x-ndjson")


if __name__ == "__main__":
    import uvicorn
    print("Starting LangChain Web Automation API server")
    print("Test endpoint: POST http://localhost:8000/query")
    uvicorn.run(app, host="0.0.0.0", port=8000)
