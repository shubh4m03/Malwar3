"""Optional presenter-path check: python -m tests.browser_smoke (Playwright + Edge)."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright, expect
from demo import Lab
from server.web import serve

async def test():
    lab=Lab(["station-01","station-02"])
    await lab.hub.start()
    for name in lab.hub.keys: lab.launch(name)
    http,url=serve(lab,0)
    try:
        async with async_playwright() as p:
            browser=await p.chromium.launch(channel="msedge", headless=True)
            page=await browser.new_page()
            errors=[]
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.goto(url)
            await expect(page.locator("#active")).to_have_text("2 / 2")
            for scenario in "ABCDE":
                await page.select_option("#scenario",scenario)
                await page.click("#start")
                await expect(page.locator("#status")).to_contain_text("playing")
                if scenario=="C":
                    await page.click("#pause")
                    await expect(page.locator("#pause")).to_have_text("Resume")
                    await page.click("#pause")
                await expect(page.locator("#status")).to_contain_text("complete", timeout=30000)
                print("scenario",scenario,flush=True)
            await page.click("#defender")
            await page.locator("#rows tr").first.click()
            assert "related_events" in await page.locator("#inspect").inner_text()
            assert await page.locator("#picture").evaluate("el=>el.naturalWidth") == 96
            await page.click("#freeze")
            for btn in ("export","pcap"):
                async with page.expect_download() as dl: await page.click("#"+btn)
                file=await (await dl.value).path()
                assert Path(file).stat().st_size>300
            await page.click("#operator")
            await page.click("#stop")
            await expect(page.locator("#active")).to_have_text("0 / 2")
            assert not errors,errors
            print("Browser controls, preview, exports and stop passed.")
            await browser.close()
    finally:
        await lab.player.reset()
        await lab.stop(list(lab.tasks))
        lab.hub.listener.close()
        await lab.hub.listener.wait_closed()
        await asyncio.to_thread(http.shutdown)
        http.server_close()
if __name__ == "__main__":
    asyncio.run(test())
