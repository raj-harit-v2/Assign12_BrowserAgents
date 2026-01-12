from rich import print
import asyncio
import yaml
from dotenv import load_dotenv
from mcp_servers.multiMCP import MultiMCP
from agent.agent_loop3 import AgentLoop
from utils.utils import log_step, log_error

# Load environment variables
load_dotenv()

async def test_form_filling():
    log_step("Starting Browser Agent Test", symbol="[Start]")

    # 1. Initialize MultiMCP
    with open("config/mcp_server_config.yaml", "r") as f:
        profile = yaml.safe_load(f)
        configs = list(profile.get("mcp_servers", []))

    multi_mcp = MultiMCP(server_configs=configs)
    await multi_mcp.initialize()
    
    # Wait for servers to be ready
    await asyncio.sleep(2) 

    # 2. Define the agent task
    task = """
    Go to "https://forms.gle/6Nc6QaaJyDvePxLv7".
    This is a test form. 
    You need to fill it out completely.
    
    1. First, run the 'run_discovery_phase' tool to find hidden clues and answer keys.
    2. Then, fill in the fields using the clues you found.
       - Use intelligent guessing for any missing labels.
       - If you found the answer for 'Course' or 'Married' in the clues, use it!
       - If you found a hidden date for DOB, use it!
    3. Click 'Submit'.
    4. IMPORTANT: After submitting, you MUST click 'View score' to see your results.
    5. Summarize the final score displayed on the page.
    """

    agent = AgentLoop(
        "prompts/perception_prompt.txt",
        "prompts/decision_prompt.txt",
        "prompts/summarizer_prompt.txt",
        multi_mcp
    )

    try:
        # 3. Run the agent
        log_step("Running Agent on Google Form", symbol="[Run]")
        result = await agent.run(task)
        
        # 4. Final verification
        log_step("Verifying Submission", symbol="[Check]")
        
        # We can inspect the agent's history or final browser state here if needed
        # But since the agent is autonomous now, we rely on its final report
        
        print(f"\n[bold green]Agent Finished![/bold green]")
        print(f"Final Result: {result}")

    except Exception as e:
        log_error("Test Failed", e)
        import traceback
        traceback.print_exc()
        
    finally:
        # Proper shutdown
        try:
            await multi_mcp.shutdown()
        except BaseException as e:
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            pass

if __name__ == "__main__":
    asyncio.run(test_form_filling())
