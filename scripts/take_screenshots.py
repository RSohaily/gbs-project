"""Rapor için uygulama ekran görüntülerini alır (çalışan uygulama gerekir).

    python scripts/take_screenshots.py http://localhost:3000
"""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000"
OUT = Path(__file__).resolve().parents[1] / "backend" / "reports" / "figures"


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)

        async def shot(name):
            await page.wait_for_timeout(2500)
            await page.screenshot(path=str(OUT / f"app_{name}.png"))

        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_selector('[data-testid="map-container"]', timeout=60000)
        await page.wait_for_timeout(4000)
        await page.mouse.click(520, 420)
        await page.wait_for_selector('[data-testid="map-click-estimate-card"]', timeout=20000)
        await shot("deger_haritasi")

        await page.click('[data-testid="layer-index"]')
        await shot("fiyat_endeksi")

        await page.click('[data-testid="nav-fiyat-kontrolu"]')
        await page.click('[data-testid="price-check-submit-btn"]')
        await page.wait_for_selector('[data-testid="price-check-result-badge"]', timeout=20000)
        await shot("fiyat_kontrolu")

        await page.click('[data-testid="nav-arama"]')
        await page.wait_for_selector('[data-testid="search-results-grid"]')
        await shot("arama")

        await page.click('[data-testid="nav-senaryo"]')
        await page.wait_for_selector('[data-testid="scenario-map"]')
        await page.wait_for_timeout(2000)
        await page.mouse.click(820, 420)
        await page.click('[data-testid="scenario-calculate-btn"]')
        await page.wait_for_selector('[data-testid="scenario-results"]', timeout=60000)
        await shot("senaryo")

        await page.click('[data-testid="nav-model-karsilastirma"]')
        await page.wait_for_selector('[data-testid="model-metrics-table"]')
        await shot("model_karsilastirma")

        await page.click('[data-testid="nav-veri-ve-model"]')
        await page.wait_for_selector('[data-testid="dataset-summary"]')
        await shot("veri_ve_model")

        await page.click('[data-testid="nav-uydu"]')
        await page.wait_for_selector('[data-testid="imagery-date"]')
        await shot("uydu")
        await browser.close()


asyncio.run(main())
