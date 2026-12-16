# Receipt Check

An OpenUI demo for reviewing receipt readings before they become draft entries. It compares a PDF text reading with an image reading. A missing total or disagreement goes to human review. An existing file ID blocks a duplicate entry. Python makes the decision; the OpenUI Renderer displays it.

Use **EN / FI** to switch languages. English is the default, and switching keeps the selected sample.

The three samples are synthetic, pre-normalized readings. The demo does not open real receipts, run OCR, call a model, or write to a spreadsheet. The standalone preview embeds decisions computed by Python. The FastAPI version recomputes them on each request.

## Run locally

This source package needs Python 3.11+ and Node.js 20.19+ or 22.12+. The first build installs the pinned frontend dependencies.

```bash
cd receipt-check
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
(cd ui && npm ci && npm run build)
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Press Ctrl+C to stop. Installing dependencies requires internet access; the demo itself needs no external services or keys.

## Test and rebuild

```bash
python -m unittest discover -s tests -v
cd ui && npm ci && npm run build
cd ..
python make_preview.py
```

Optional browser smoke test: install Playwright, run `python -m playwright install chromium`, then run `python tests/browser_smoke.py`. An existing Chromium executable can be selected with `CHROMIUM_BIN`.

## Demo cases

1. Conflicting totals: EUR 10.00 in PDF text versus EUR 12.40 on the visible receipt. The result requires human review.
2. Matching receipt: both readings agree; the result is ready for a draft.
3. Duplicate receipt: the file ID is already in the register, so no new entry is needed.

Built for the Burn The Chat Application track by [DigiVeli](https://digiveli.com/).
