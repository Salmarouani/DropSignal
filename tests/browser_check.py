"""Optional browser smoke test. Run server on localhost:8000, install playwright and Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000",wait_until="networkidle")
    page.wait_for_function("document.querySelector('#totalFlow').textContent !== '—'")
    page.screenshot(path=str(ROOT/"docs"/"overview-normal.png"),full_page=True)
    page.locator("#faultType").select_option("leak")
    page.locator("#scenarioZone").select_option("B")
    page.locator("#inject").click()
    page.wait_for_function("document.querySelector('#diagnosis h3').textContent === 'Pipe leakage'")
    page.wait_for_function("document.querySelector('#repair').disabled === false")
    assert "Zone B" in page.locator("#scenarioTruth").inner_text()
    assert float(page.locator("#excessFlow").inner_text().replace(",",""))>0
    page.screenshot(path=str(ROOT/"docs"/"overview-leak.png"),full_page=True)
    page.locator("#days").fill("15")
    assert page.locator("#daysVal").inner_text()=="15 days"
    page.locator("#repair").click()
    page.wait_for_function("document.querySelector('#scenarioTruth').textContent.includes('No injected faults')")
    page.locator("button[data-page=incidents]").click()
    assert "Pipe leakage" in page.locator("#incidentList").inner_text()
    page.locator("button[data-page=model]").click()
    page.wait_for_selector(".matrix")
    page.screenshot(path=str(ROOT/"docs"/"model-lab.png"),full_page=True)
    page.locator("button[data-page=guide]").click()
    assert "Service architecture" in page.locator("#guide").inner_text()
    page.locator("button[data-page=overview]").click()
    with page.expect_download() as dl:page.locator("#download").click()
    assert dl.value.suggested_filename=="dropsignal-readings.csv"
    assert not errors,errors
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path=str(ROOT/"docs"/"mobile-preview.png"),full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    browser.close()
print("Browser smoke test passed")
