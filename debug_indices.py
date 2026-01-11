import asyncio
import json
from browserMCP.mcp_utils.utils import get_browser_session
from browserMCP.mcp_utils.page_to_enhanced_json import get_enhanced_page_json
from dotenv import load_dotenv

async def debug_indices():
    load_dotenv()
    session = await get_browser_session()
    await session.start()
    page = await session.get_current_page()
    await page.goto("https://forms.gle/6Nc6QaaJyDvePxLv7")
    await asyncio.sleep(3) # Wait for load
    
    structure = await get_enhanced_page_json(session)
    # Save to file for inspection
    with open("indices_debug.json", "w") as f:
        json.dump(structure, f, indent=2)
    
    print("Indices captured in indices_debug.json")
    await session.stop()

if __name__ == "__main__":
    asyncio.run(debug_indices())
