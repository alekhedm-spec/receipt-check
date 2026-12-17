"""Pure decision logic for normalized readings."""
from dataclasses import dataclass
from datetime import date
import json

@dataclass(frozen=True)
class Reading:
    day: date
    currency: str
    cents: int | None

@dataclass(frozen=True)
class Decision:
    code: str
    reason: str
    fields: tuple[int, ...] = ()

def decide(text: Reading, image: Reading, known: bool = False) -> Decision:
    if known:
        return Decision("NO_NEW_ROW", "duplicate")
    if text.cents is None or image.cents is None:
        return Decision("REVIEW", "missing_total")
    fields = tuple(i for i, (a, b) in enumerate(zip(
        (text.day, text.currency, text.cents), (image.day, image.currency, image.cents))) if a != b)
    if fields:
        return Decision("REVIEW", "mismatch", fields)
    return Decision("DRAFT_READY", "match")

reasons = {
    "en": {
        "ocr_unreliable": "OCR did not return a reliable total. Review it manually.",
        "duplicate": "This file ID is already in the register. No new entry is needed.",
        "missing_total": "One reading is missing the total. Review it manually.",
        "mismatch": "The readings disagree on: {}. Review it manually.",
        "match": "Date, currency, and total match. Ready for a draft; nothing was saved.",
    },
    "fi": {
        "ocr_unreliable": "Tekstintunnistus ei antanut luotettavaa summaa. Tarkista käsin.",
        "duplicate": "Tiedostotunniste löytyy jo rekisteristä. Uutta riviä ei tarvita.",
        "missing_total": "Toisesta lukutavasta puuttuu yhteissumma. Tarkista käsin.",
        "mismatch": "Ero lukutapojen välillä: {}. Tarkista käsin.",
        "match": "Päiväys, valuutta ja yhteissumma täsmäävät. Valmis luonnokseksi, ei kirjattu.",
    },
}
fields_by_lang = {"en": ("date", "currency", "total"), "fi": ("päiväys", "valuutta", "yhteissumma")}

def display(r: Reading, lang: str) -> str:
    sep = "," if lang == "fi" else "."
    day = r.day.strftime("%d.%m.%Y") if lang == "fi" else r.day.isoformat()
    amount = ("Ei luettu" if lang == "fi" else "Not available") if r.cents is None else (
        f"{r.cents // 100}{sep}{r.cents % 100:02d} {r.currency}")
    return f"{day} · {amount}"

def as_openui(label: str, text: Reading, image: Reading, decision: Decision, lang: str = "en") -> str:
    fields = ", ".join(fields_by_lang[lang][i] for i in decision.fields)
    args = (label, decision.code, display(text, lang), display(image, lang),
            reasons[lang][decision.reason].format(fields), lang)
    return "root = ReceiptDecision(" + ", ".join(json.dumps(a, ensure_ascii=False) for a in args) + ")"
