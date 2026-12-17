import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { createLibrary, defineComponent, Renderer } from "@openuidev/react-lang";
import { z } from "zod/v4";
import "./style.css";

const receiptImage = "/samples/monid-receipt.png";
const words = {
  en: {
    title: "Receipt Check", eyebrow: "01 / RECEIPT REVIEW · LOCAL DEMO",
    intro: "One receipt, two readings. When they disagree, the receipt is flagged for human review.",
    choose: "Choose a sample receipt", result: "Review result", pdf: "PDF text layer", image: "Visible receipt",
    conflict: "Conflicting totals", match: "Matching receipt", duplicate: "Duplicate receipt",
    REVIEW: "Needs review", DRAFT_READY: "Ready for draft", NO_NEW_ROW: "No new entry",
    monid: "Monid OCR", evidence: "Synthetic receipt image", pdfLink: "Open demo PDF",
    attribution: { simulation:"Simulated OCR response · No request sent", monid:"Result captured from Monid / Strale OCR",
      unavailable:"No usable Monid result", uncertain:"Monid OCR was uncertain" },
    loading: "Checking…", failed: "Could not display the result. Nothing was saved.", language: "Language",
    preview: "Offline preview · Examples evaluated by Python",
    live: "Synthetic examples · No bookkeeping",
    christmas: "Merry Christmas and a Happy New Year!", signature: "Warm wishes from",
  },
  fi: {
    title: "Kuittivahti", eyebrow: "01 / KUITTIEN TARKISTUS · PAIKALLINEN DEMO",
    intro: "Sama kuitti, kaksi lukutapaa. Kun lukemat eivät täsmää, kuitti ohjataan tarkistettavaksi.",
    choose: "Valitse esimerkkikuitti", result: "Tarkistuksen tulos", pdf: "PDF:n tekstikerros", image: "Kuitista nähty",
    conflict: "Eri summa", match: "Täsmäävä kuitti", duplicate: "Jo nähty kuitti",
    REVIEW: "Tarkista käsin", DRAFT_READY: "Valmis luonnokseksi", NO_NEW_ROW: "Ei uutta riviä",
    monid: "Monid-tekstintunnistus", evidence: "Synteettinen kuittikuva", pdfLink: "Avaa testi-PDF",
    attribution: { simulation:"Simuloitu OCR-vastaus · Ei verkkokutsua", monid:"Monid / Strale OCR:n palauttama tulos",
      unavailable:"Monidilta ei saatu käyttökelpoista tulosta", uncertain:"Monidin tekstintunnistus oli epävarma" },
    loading: "Tarkistetaan…", failed: "Tarkistusta ei voitu näyttää. Mitään ei kirjattu.", language: "Kieli",
    preview: "Esikatselu · Pythonin valmiiksi laskemat esimerkit",
    live: "Synteettiset esimerkit · Ei kirjauksia",
    christmas: "Hyvää joulua ja onnellista uutta vuotta!", signature: "Terveisin",
  },
};
const tones = { REVIEW:"review", DRAFT_READY:"ready", NO_NEW_ROW:"duplicate" };
const ReceiptDecision = defineComponent({
  name: "ReceiptDecision",
  description: "Compares normalized text and image readings and shows the Python backend's decision.",
  props: z.object({ name: z.string(), status: z.enum(["REVIEW","DRAFT_READY","NO_NEW_ROW"]),
    textReading: z.string(), imageReading: z.string(), reason: z.string(), lang: z.enum(["en","fi"]) }),
  component: ({ props, bindSource }) => {
    const t = words[props.lang];
    return <article className={tones[props.status]} {...bindSource?.()} data-decision={props.status}>
      <div className="cardhead"><div><p className="eyebrow">{t.result}</p><h2>{props.name}</h2></div>
        <span className="badge">{t[props.status]}</span></div>
      <dl className="readings"><div><dt>{t.pdf}</dt><dd>{props.textReading}</dd></div>
        <div><dt>{t.image}</dt><dd>{props.imageReading}</dd></div></dl>
      <p className="reason">{props.reason}</p>
    </article>;
  },
});
const library = createLibrary({ components: [ReceiptDecision], root: "ReceiptDecision" });
const cases = ["conflict", "match", "duplicate", "monid"];
function App() {
  const [lang, setLang] = useState("en");
  const [selected, setSelected] = useState("conflict");
  const [view, setView] = useState({ key: null });
  const [renderError, setRenderError] = useState(false);
  const t = words[lang];
  const key = lang + "/" + selected;
  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t.title;
  }, [lang, t]);
  useEffect(() => {
    const controller = new AbortController();
    const embedded = window.KUITTIVAHTI_PREVIEW;
    const request = embedded ? Promise.resolve({ok: true, json: async () => embedded[lang][selected]}) :
        fetch("/api/cases/" + selected + "?lang=" + lang, { signal: controller.signal });
    request.then(r => {
      if (!r.ok) throw Error("Receipt check failed");
      return r.json();
    }).then(data => {
      if (!controller.signal.aborted) setView({key, data});
    }).catch(() => {
      if (!controller.signal.aborted) setView({key, failed: true});
    });
    return () => controller.abort();
  }, [selected, lang, key]);
  const active = key === view.key ? view : {};
  return <main>
    <div className="topline">
      <p className="eyebrow top">{t.eyebrow}</p>
      <div className="languages" role="group" aria-label={t.language}>
        {Object.keys(words).map(id => <button key={id} type="button" lang={id}
          aria-label={id === "en" ? "English" : "Suomi"} aria-pressed={lang === id}
          onClick={() => { if (lang !== id) { setRenderError(false); setLang(id); } }}>{id.toUpperCase()}</button>)}
      </div>
    </div>
    <h1>{t.title}</h1>
    <p className="intro">{t.intro}</p>
    <div className="choices" role="group" aria-label={t.choose}>{cases.map((id,i) =>
      <button key={id} type="button" aria-pressed={selected === id} onClick={() => {
        if (selected !== id) { setRenderError(false); setSelected(id); }
      }}><small>0{i+1}</small> {t[id]}</button>)}</div>
    <section className="result" aria-live="polite">
      {active.failed || renderError ? <p role="alert">{t.failed}</p> :
      active.data ? <Renderer key={key} library={library} response={active.data.openui} isStreaming={false}
                        onError={errors => { if (errors.length) setRenderError(true); }} /> :
      <p role="status">{t.loading}</p>}
      {selected === "monid" && active.data?.source && !renderError ? <figure className="ocr-proof">
        <img src={window.KUITTIVAHTI_SAMPLE ?? receiptImage} alt={t.evidence} width="400" height="214" />
        <figcaption><strong>{t.attribution[active.data.source] ?? t.attribution.unavailable}</strong>
          {!window.KUITTIVAHTI_PREVIEW ? <p><a href="/samples/monid-receipt.pdf">{t.pdfLink}</a></p> : null}
        </figcaption>
      </figure> : null}
    </section>
    <footer><span>{window.KUITTIVAHTI_PREVIEW ? t.preview : t.live}</span><span>Python + FastAPI / OpenUI</span></footer>
    <aside className="holiday"><span aria-hidden="true">✦</span><div><strong>{t.christmas}</strong>
      <p>{t.signature} <a href="https://digiveli.com/">digiveli.com</a></p></div></aside>
  </main>;
}
createRoot(document.getElementById("root")).render(<App />);
