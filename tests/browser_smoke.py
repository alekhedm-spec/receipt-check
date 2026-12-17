"""Optional regression: python tests/browser_smoke.py on a built tree."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}"
with subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)],
                      cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as server:
    try:
        for i in range(50):
            try:
                with urlopen(url + "/api/cases/conflict", timeout=.25): break
            except OSError:
                if server.poll() is not None: raise RuntimeError("Demo server exited")
                time.sleep(.08)
        else: raise RuntimeError("Demo server unavailable")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"), args=["--no-sandbox"])
            page = browser.new_page(viewport={"width":375,"height":812})
            errors = []
            unexpected = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/")
                       else (unexpected.append(route.request.url), route.abort()))
            page.goto(url)
            for button, expected, label in [
                (None,"REVIEW","Needs review"),
                ("Matching receipt","DRAFT_READY","Ready for draft"),
                ("Duplicate receipt","NO_NEW_ROW","No new entry")]:
                if button: page.get_by_role("button", name=button).click()
                result = page.locator(f'article[data-decision="{expected}"]')
                expect(result.get_by_text(label,exact=True)).to_be_visible(timeout=5000)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_role("button", name="Monid OCR").click()
            expect(page.get_by_text("Simulated OCR response · No request sent", exact=True)).to_be_visible()
            expect(page.get_by_text("12.40 EUR", exact=False)).to_be_visible()
            image = page.get_by_alt_text("Synthetic receipt image")
            expect(image).to_have_js_property("complete", True)
            expect(image).to_have_js_property("naturalWidth", 400)
            pdf = page.request.get(url + "/samples/monid-receipt.pdf")
            assert pdf.ok and pdf.body().startswith(b"%PDF-")
            page.get_by_role("button", name="Suomi").click()
            expect(page.get_by_text("Simuloitu OCR-vastaus · Ei verkkokutsua", exact=True)).to_be_visible()
            expect(page.get_by_text("12,40 EUR", exact=False)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            assert not unexpected, unexpected
            print("Chromium: 4/4 cases rendered by OpenUI, including bilingual Monid simulation; 375 px without horizontal overflow; zero nonlocal requests.")
    finally:
        server.terminate()
