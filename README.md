# Receipt Check + Monid

The existing bilingual Receipt Check demo now has a fourth case, **Monid OCR**. It compares two readings of one synthetic receipt. The attached PDF text layer says **EUR 10.00**; its visible image says **EUR 12.40**. Python extracts the PDF layer, optionally reads the image via Monid / Strale OCR, and generates the OpenUI card. A missing, ambiguous, or low-confidence result goes to manual review. The date and currency are fixed for the test receipt; this is not a general invoice parser or bookkeeping app.

**EN / FI** keeps the selected case. The three original samples still use fabricated readings. The Monid case is visibly marked **Simulated OCR response** until you run the optional command below. No upload forms or bookkeeping writes. Neither opening the site, reloading it, nor switching languages can call Monid.

## Run locally

Requires Python 3.11+. The downloadable ZIP already contains the compiled browser app; no Node install is needed for it. If building from source without `ui/dist`, use Node.js 20.19+ or 22.12+ and run `(cd ui && npm ci && npm run build)` first.

```bash
cd receipt-check
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000, choose **Monid OCR**. The standalone HTML preview is intentionally a simulation and runs without installation.

## One real OCR call for the competition recording (optional, not tested live)

1. Check your [Monid credits](https://app.monid.ai/). Check the endpoint schema and flat price via Monid Inspect: provider `api.strale.io`, endpoint `/x402/image-to-text`, query field `base64`. If Inspect reports a different endpoint, an unavailable route, or a price you don't accept, do not run. [Monid OCR guide](https://monid.ai/blog/read-text-off-a-screenshot-or-scan), [Run API](https://monid.ai/docs/api-reference/runs/start-an-endpoint-run).
2. In a second terminal in the same folder and virtual environment, run `python monid_ocr.py`. Type `MONID` to confirm one credit-billed attempt, then enter your own Monid key at the hidden prompt. Never share it in chat, in Git or in the recording.
3. Reload the local page and choose **Monid OCR**. An accepted OCR reading is labelled **Result captured from Monid / Strale OCR**. A failed or uncertain run is labelled as such and routes to review. Don’t imply the simulated response was a live run. If it fails, check Monid’s run list before deciding whether to retry.

The script has one network call, no automatic retries and no redirects. Monid's `maxCost` is an **estimated-cost guard** of $0.07, not a universal billing cap. The only image sent is the hash-pinned synthetic PNG. The key stays in process memory; only the derived total, source state and fixture fingerprint are saved in the gitignored `.monid-demo-result.json`. To return to simulation, remove that exact local file. The live provider path has not been tested; no OCR credits were used to prepare this demo.

## Verify

```bash
python -m unittest discover -s tests -v
```

Optional browser regression: install Playwright, install Chromium via `python -m playwright install chromium`, and run `python tests/browser_smoke.py`. Set `CHROMIUM_BIN` to use an existing installation. Run these on a clean copy without a saved OCR result. The tests use simulated responses and no provider credits.

## 60-second recording outline (after a verified Monid run)

- **0–12 s**: “Receipt Check catches a disagreement between what a PDF looks like and what its text layer says.”
- **12–36 s**: Select **Monid OCR**. Point to the visible **12.40 EUR**, the PDF text reading **10.00 EUR**, and the captured Monid label. “Monid reads the receipt image. Python compares the two totals. OpenUI shows what a person needs to review.”
- **36–50 s**: Switch to **Matching receipt**, then **Duplicate receipt**. “Matching readings are draft-ready, while already-seen file IDs do not create an entry. Nothing is written.”
- **50–60 s**: Switch to FI and back. “English and Finnish see the same decision. Happy holidays from digiveli.com.”

Record only the demo browser window. Keep the key prompt and Monid account interface out of the recording.
