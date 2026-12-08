"""Test : Geneanet est-il lisible depuis GitHub Actions avec Playwright ?"""
import sys
from playwright.sync_api import sync_playwright

URL = "https://gw.geneanet.org/martig00?lang=fr&n=arnould&oc=1&p=eugenie"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)   # pas d'écran sur GitHub Actions
    ctx = browser.new_context(locale="fr-FR", viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    resp = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)                   # laisse le temps aux scripts / contrôles anti-robot

    print("Statut HTTP :", resp.status if resp else "?")
    print("URL finale  :", page.url)
    print("Titre       :", page.title())
    text = page.locator("body").inner_text()
    print("Taille du texte :", len(text), "caractères")
    print("--- début de page ---")
    print(text[:1500])

    page.screenshot(path="eugenie.png", full_page=True)
    open("eugenie.txt", "w", encoding="utf-8").write(text)
    open("eugenie.html", "w", encoding="utf-8").write(page.content())
    browser.close()

low = text.lower()
if any(k in low for k in ("captcha", "verify you are human", "access denied", "just a moment")):
    print("⚠ Page de contrôle anti-robot probable")
    sys.exit(2)
