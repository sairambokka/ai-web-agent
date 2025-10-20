from langchain_community.agent_toolkits import PlayWrightBrowserToolkit
from playwright.async_api import async_playwright
from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic
import asyncio
import sys
from dotenv import load_dotenv

load_dotenv()

async def main():
    # Get user input from command line or prompt
    if len(sys.argv) > 1:
        user_query = " ".join(sys.argv[1:])
    else:
        user_query = input("Enter your automation task: ")

    if not user_query.strip():
        print("Error: No task provided")
        sys.exit(1)

    print(f"\nExecuting task: {user_query}\n")

    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(headless=True)
    toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=browser)
    tools = toolkit.get_tools()

    llm = ChatAnthropic(
        model_name="claude-haiku-4-5-20251001", temperature=0
    )

    system_prompt = "You are a helpful web automation assistant. Use the available tools to navigate websites and extract information."

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=system_prompt
    )

    async for step in agent.astream(
        {"messages": [("user", user_query)]},
        stream_mode="values",
    ):
        step["messages"][-1].pretty_print()

    # Cleanup
    await browser.close()
    await playwright.stop()

asyncio.run(main())
