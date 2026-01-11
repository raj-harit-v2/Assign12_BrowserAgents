import asyncio
import json
from browserMCP.browser.session import BrowserSession
from browserMCP.browser.profile import BrowserProfile
from browserMCP.mcp_utils.page_to_enhanced_json import get_enhanced_page_json

async def dump_form():
    profile = BrowserProfile(headless=False)
    session = BrowserSession(profile=profile)
    await session.start()
    page = await session.get_current_page()
    await page.goto("https://forms.gle/6Nc6QaaJyDvePxLv7")
    await asyncio.sleep(5)
    
    structure = await get_enhanced_page_json(session)
    with open("form_structure_dump.json", "w", encoding="utf-8") as f:
        json.dump(structure, f, indent=2)
    
    print("Dump complete. Check form_structure_dump.json")
    await session.stop()

if __name__ == "__main__":
    asyncio.run(dump_form())
