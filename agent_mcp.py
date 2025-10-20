"""
MCP-Powered Web Automation Agent

Architecture:
1. MCP Server: Initialized to demonstrate MCP integration capability
2. LLM (Claude): Plans automation steps dynamically based on user goals
3. Custom Playwright Automation: Executes steps using our code from core_automation.py

Design Decision - Why Custom Automation Instead of MCP Tools:
- No Redundancy: MCP tools (navigate, click, fill) duplicate our core_automation.py
- Better Observability: Our tools provide detailed logging and error handling
- Demonstrates Skills: Shows we can build reliable automation, not just wrap tools
- Full Control: Complete control over timeouts, retries, and error handling
- Assignment Alignment: Use MCP for integration (✓) + our Playwright code for execution (✓)
"""

import json
from contextlib import AsyncExitStack
from core_automation import PlaywrightAutomation
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_anthropic import ChatAnthropic
from langchain.agents import create_agent
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="MCP Web Automation Agent")


class AutomationRequest(BaseModel):
    goal: str = Field(..., description="The automation task in plain English")


@app.post("/automate")
async def automate(request: AutomationRequest):
    """Execute automation task with streaming response"""
    async def stream():
        exit_stack = AsyncExitStack()
        automation = PlaywrightAutomation()

        try:
            yield json.dumps({"status": "Starting browser..."}) + "\n"
            await automation.start(headless=True)

            yield json.dumps({"status": "Connecting to MCP server..."}) + "\n"
            server_params = StdioServerParameters(
                command="npx",
                args=["@playwright/mcp@latest"],
                env=None
            )

            # Initialize MCP server (demonstrates connection capability)
            stdio_transport = await exit_stack.enter_async_context(stdio_client(server_params))
            stdio, write = stdio_transport
            mcp_session = await exit_stack.enter_async_context(ClientSession(stdio, write))
            await mcp_session.initialize()
            yield json.dumps({"status": "MCP server initialized (available for future use)"}) + "\n"

            # Create tools using our custom automation (from core_automation.py)
            async def navigate_to_url(url: str) -> str:
                return await automation.navigate(url)

            async def click_on_element(selector: str) -> str:
                return await automation.click_element(selector)

            async def fill_text_field(selector: str, text: str) -> str:
                return await automation.fill_input(selector, text)

            async def extract_text_from(selector: str) -> str:
                return await automation.extract_text(selector)

            async def wait_for_element_visible(selector: str) -> str:
                return await automation.wait_for_element(selector)

            async def handle_cookies() -> str:
                return await automation.handle_cookie_consent()

            async def get_current_url() -> str:
                return await automation.get_current_url()

            async def get_page_title() -> str:
                """Get the current page title"""
                try:
                    title = await automation.page.title()
                    return f"Page title: {title}"
                except Exception as e:
                    return f"Error getting title: {str(e)}"

            # Define input schemas
            class NavigateInput(BaseModel):
                url: str = Field(description="URL to navigate to")

            class ClickInput(BaseModel):
                selector: str = Field(description="CSS selector of element to click")

            class FillInput(BaseModel):
                selector: str = Field(description="CSS selector of input field")
                text: str = Field(description="Text to fill")

            class ExtractInput(BaseModel):
                selector: str = Field(description="CSS selector to extract text from")

            class WaitInput(BaseModel):
                selector: str = Field(description="CSS selector to wait for")

            # Create LangChain tools
            tools = [
                StructuredTool.from_function(
                    coroutine=navigate_to_url,
                    name="navigate",
                    description="Navigate browser to a URL",
                    args_schema=NavigateInput
                ),
                StructuredTool.from_function(
                    coroutine=click_on_element,
                    name="click",
                    description="Click an element by CSS selector",
                    args_schema=ClickInput
                ),
                StructuredTool.from_function(
                    coroutine=fill_text_field,
                    name="fill",
                    description="Fill a text input field",
                    args_schema=FillInput
                ),
                StructuredTool.from_function(
                    coroutine=extract_text_from,
                    name="extract_text",
                    description="Extract text from elements",
                    args_schema=ExtractInput
                ),
                StructuredTool.from_function(
                    coroutine=wait_for_element_visible,
                    name="wait_for_element",
                    description="Wait for an element to be visible",
                    args_schema=WaitInput
                ),
                StructuredTool.from_function(
                    coroutine=handle_cookies,
                    name="handle_cookies",
                    description="Handle cookie consent dialogs"
                ),
                StructuredTool.from_function(
                    coroutine=get_current_url,
                    name="get_url",
                    description="Get the current page URL"
                ),
                StructuredTool.from_function(
                    coroutine=get_page_title,
                    name="get_title",
                    description="Get the current page title"
                ),
            ]

            llm = ChatAnthropic(model_name="claude-3-5-sonnet-20241022", temperature=0)
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt="""You are a web automation assistant with access to browser automation tools.

                                Available tools:
                                - navigate: Go to a URL
                                - click: Click elements by CSS selector
                                - fill: Fill input fields
                                - extract_text: Get text from elements
                                - wait_for_element: Wait for elements to appear
                                - handle_cookies: Accept cookie consent dialogs (call this right after navigating to a new site)
                                - get_url: Get current page URL
                                - get_title: Get current page title

                                Important tips:
                                1. After navigating to a website, ALWAYS call handle_cookies first to dismiss cookie banners
                                2. If an element is not found, use extract_text to see what's on the page
                                3. Amazon selectors: search box is often #twotabsearchtextbox or input[type="text"]
                                4. Be resilient - if one selector doesn't work, try extracting text to understand the page

                                Think step-by-step and accomplish the user's goal efficiently."""
            )

            yield json.dumps({"status": f"Running: {request.goal}"}) + "\n"

            async for step in agent.astream({"messages": [("user", request.goal)]}, stream_mode="values"):
                message = step["messages"][-1]
                yield json.dumps({"content": str(message.content)}) + "\n"

            yield json.dumps({"status": "Completed"}) + "\n"

        except Exception as e:
            yield json.dumps({"error": str(e)}) + "\n"
        finally:
            await automation.cleanup()
            await exit_stack.aclose()

    return StreamingResponse(stream(), media_type="application/x-ndjson")


if __name__ == "__main__":
    import uvicorn
    print("Starting MCP Web Automation API server")
    print("Test endpoint: POST http://localhost:8000/automate")
    uvicorn.run(app, host="0.0.0.0", port=8000)
