"""Optional UI smoke test. Use a disposable demo database with seed data."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 1350, "height": 900})
    page.goto(os.getenv("WEB", "http://localhost:8088/"))
    page.get_by_text("Vue d’ensemble").wait_for()
    page.get_by_text("Simuler une opération").click()
    page.get_by_text("Analyser l’opération").click()
    page.get_by_text("Détail de l’opération").wait_for()
    page.locator("textarea").fill("Appel de contrôle simulé")
    page.get_by_text("Confirmer la fraude et refuser").click()
    page.get_by_text("Conclusion", exact=False).wait_for()
    page.keyboard.press("Escape")
    page.set_viewport_size({"width": 390, "height": 840})
    assert page.evaluate("document.documentElement.scrollWidth") == 390
    browser.close()
