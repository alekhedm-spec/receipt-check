"""One explicit Monid OCR call on the bundled synthetic receipt, never on a user file."""
import base64
from datetime import date
import getpass
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "ui" / "public" / "samples"
PNG = SAMPLES / "monid-receipt.png"
PDF = SAMPLES / "monid-receipt.pdf"
STATE = ROOT / ".monid-demo-result.json"
PNG_SHA256 = "c35e93be39404c36c1cbe241872b6453bf036836c80e8f744d3fbe2ddcd531a2"
TAG = "receipt-check-synthetic-demo"
PROVIDER = "api.strale.io"
ENDPOINT = "/x402/image-to-text"
MAX_COST = 0.07  # API estimate guard, not a hard cap on metered services
FIXTURE_DAY = date(2026, 12, 16)
TOTAL = re.compile(r"^[ \t]*(?:GRAND[ \t]+TOTAL|TOTAL|YHTEENSÄ)[ \t]*:?[ \t]*(?:€[ \t]*)?([0-9]{1,6})[.,]([0-9]{2})(?:[ \t]*(?:EUR|€))?[ \t]*$", re.I | re.M)


def extract_total(text: object) -> int | None:
    if not isinstance(text, str) or len(text) > 4000:
        return None
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # More than one total line is ambiguous even if one of them parses.
    total_lines = re.findall(r"^[ \t]*(?:GRAND[ \t]+TOTAL|TOTAL|YHTEENSÄ)\b", text, re.I | re.M)
    matches = TOTAL.findall(text)
    if len(matches) != 1 or len(total_lines) != 1:
        return None
    whole, cents = matches[0]
    return int(whole) * 100 + int(cents)


def pdf_total() -> int | None:
    return extract_total(PdfReader(PDF).pages[0].extract_text())


def fixture_hash() -> str:
    return hashlib.sha256(PNG.read_bytes() + PDF.read_bytes()).hexdigest()


def read_saved(path=STATE) -> dict:
    try:
        if path.stat().st_size > 2048:
            raise ValueError
        saved = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(saved, dict) or saved.get("fixture") != fixture_hash():
            raise ValueError
        source, cents = saved.get("source"), saved.get("cents")
        if source == "monid" and type(cents) is int and 0 <= cents <= 99_999_999:
            return {"source": "monid", "cents": cents}
        if source in ("uncertain", "unavailable") and cents is None:
            return {"source": source, "cents": None}
        raise ValueError
    except FileNotFoundError:
        return {"source": "simulation", "cents": 1240}
    except (OSError, ValueError):
        return {"source": "unavailable", "cents": None}


def parse_run(run: object) -> dict:
    unavailable = {"source": "unavailable", "cents": None}
    if not isinstance(run, dict) or run.get("status") != "COMPLETED":
        return unavailable
    response = run.get("providerResponse")
    if not isinstance(response, dict) or type(response.get("httpStatus")) is not int or not 200 <= response["httpStatus"] < 300 or response.get("error"):
        return unavailable
    output = run.get("output")
    total = None
    if isinstance(output, dict) and output.get("confidence") == "high":
        total = extract_total(output.get("text"))
    return {"source": "monid", "cents": total} if total is not None else {"source": "uncertain", "cents": None}


def run_once(key: str, transport: httpx.BaseTransport | None = None) -> dict:
    png = PNG.read_bytes()
    if hashlib.sha256(png).hexdigest() != PNG_SHA256 or len(png) > 3000:
        raise ValueError("Unexpected demo fixture")
    body = {
        "provider": PROVIDER, "endpoint": ENDPOINT, "tag": TAG,
        "maxCost": MAX_COST,
        "input": {"queryParams": {"base64": base64.b64encode(png).decode("ascii")}},
    }
    with httpx.Client(timeout=45.0, follow_redirects=False, trust_env=False, transport=transport) as client:
        response = client.post("https://api.monid.ai/v1/run", json=body,
                               headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 200 or len(response.content) > 64_000:
            return {"source": "unavailable", "cents": None}
        return parse_run(response.json())


def save(result: dict, path=STATE) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump({**result, "fixture": fixture_hash()}, handle)
            handle.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main() -> int:
    if not sys.stdin.isatty():
        print("Use an interactive terminal. No request was sent.")
        return 2
    print("Sends ONLY the bundled synthetic PNG to Monid / Strale. One credit-billed attempt, no retries.")
    print("Check the listed endpoint and price first. Estimated-cost guard: USD 0.07.")
    if input("Type MONID to authorize this one attempt: ").strip() != "MONID":
        print("Cancelled. No request was sent.")
        return 2
    key = getpass.getpass("Monid API key (hidden; not saved): ").strip()
    if not key:
        print("No key. No request was sent.")
        return 2
    # Discard earlier displayed evidence before the attempt; never leave stale success on failure.
    save({"source": "unavailable", "cents": None})
    try:
        result = run_once(key)
    except (httpx.HTTPError, ValueError, OSError):
        result = {"source": "unavailable", "cents": None}
    save(result)
    if result["source"] != "monid":
        print("No reliable total. Open the Monid OCR sample to see manual review. Check Monid runs before retrying.")
        return 1
    print("Monid OCR result saved locally. Reload the demo and select the Monid OCR sample.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
