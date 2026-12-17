from datetime import date
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from receipt import Decision, Reading, decide, as_openui
from monid_ocr import FIXTURE_DAY, pdf_total, read_saved

app = FastAPI(title="Receipt Check", docs_url=None, redoc_url=None, openapi_url=None)
day = date(2026, 12, 16)
full = Reading(day, "EUR", 1240)
cases = {
    "conflict": (Reading(day, "EUR", 1000), full, False),
    "match": (full, full, False),
    "duplicate": (full, full, True),
}
labels = {
    "en": dict(conflict="Conflicting totals", match="Matching receipt", duplicate="Duplicate receipt"),
    "fi": dict(conflict="Eri summa", match="Täsmäävä kuitti", duplicate="Jo nähty kuitti"),
}

@app.get("/api/cases/{case_id}")
def get_case(case_id: str, lang: Literal["en", "fi"] = "en"):
    if case_id == "monid":
        saved = read_saved()
        pdf = Reading(FIXTURE_DAY, "EUR", pdf_total())
        picture = Reading(FIXTURE_DAY, "EUR", saved["cents"])
        source = saved["source"]
        result = decide(pdf, picture)
        if source in ("unavailable", "uncertain"):
            result = Decision("REVIEW", "ocr_unreliable")
        label = "Monid OCR" if lang == "en" else "Monid-tekstintunnistus"
        return {"case": case_id, "status": result.code, "source": source,
                "openui": as_openui(label, pdf, picture, result, lang)}
    if case_id not in cases:
        raise HTTPException(404, "Unknown sample case" if lang == "en" else "Tuntematon esimerkki")
    text, image, known = cases[case_id]
    result = decide(text, image, known)
    return {"case": case_id, "status": result.code, "openui": as_openui(labels[lang][case_id], text, image, result, lang)}

dist = Path(__file__).parent / "ui" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="demo")
