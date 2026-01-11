from patchright.async_api import async_playwright
import asyncio

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        print(f"Page type: {type(page)}")
        print(f"Has accessibility: {hasattr(page, 'accessibility')}")
        if hasattr(page, 'accessibility'):
            print(f"Accessibility type: {type(page.accessibility)}")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test())
