from rich import print
import asyncio
import yaml
from dotenv import load_dotenv
from mcp_servers.multiMCP import MultiMCP
from agent.agent_loop3 import AgentLoop
from utils.utils import log_step, log_error

async def test_form_filling():
    load_dotenv()
    
    # 1. Load MCP servers
    with open("config/mcp_server_config.yaml", "r") as f:
        profile = yaml.safe_load(f)
        configs = list(profile.get("mcp_servers", []))

    multi_mcp = MultiMCP(server_configs=configs)
    await multi_mcp.initialize()

    # 2. Initialize AgentLoop
    loop = AgentLoop(
        perception_prompt="prompts/perception_prompt.txt",
        decision_prompt="prompts/decision_prompt.txt",
        summarizer_prompt="prompts/summarizer_prompt.txt",
        multi_mcp=multi_mcp
    )

    # 3. Define the task
    query = """Navigate to https://forms.gle/6Nc6QaaJyDvePxLv7 and perform the following:
    1. Fill the form fields strictly matching these labels:
       - 'What is his/her email id?': raj.harit.01@gmail.com
       - 'What is the name of your Master?': Antigravity
       - 'Which course is he/she taking?': Choose 'ERA'
       - 'Is he/she married?': Choose 'Maybe'
       - 'What is his/her Date of Birth?': 01/01/2000
       - 'What course is he/her in?': AI Development
    2. IMPORTANT: Do not rely on fixed indices (like 0, 1, 2) as they change. Look for the exact label text in the 'page_structure' and interact with the 'interactive' element that follows it.
    3. Verify all text inputs are filled.
    4. DO NOT SUBMIT the form. Once all fields are filled, use the 'done' tool to signal you are ready for inspection."""

    try:
        log_step("Starting Form Filling Task", symbol="[Start]")
        result = await loop.run(query)
        log_step("Final Result", symbol="[Finish]")
        print(f"\n{result}")
    except Exception as e:
        log_error("Task failed", e)
    finally:
        await asyncio.sleep(2)
        await multi_mcp.shutdown()

if __name__ == "__main__":
    asyncio.run(test_form_filling())
