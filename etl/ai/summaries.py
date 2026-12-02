"""Country summary (spec 022): a short pt-BR text built by a FORMULA from facts the Atlas API already serves.

Facts: read from the Atlas API itself (ATLAS_API_URL, default production): country, profile, economy, history, leaders.
Text: `template()` fills fixed pt-BR sentences with those facts (free, deterministic, nothing invented).
Until 2026-12 a model reworded the text and a check kept it only if no number changed. That check could not catch a number moved
to another indicator or a new claim without numbers, so the rewording was removed (docs/plano-evolucao.md §5.1, option A).
"""

import json
import os
import re
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import httpx

from etl.settings import get_etl_settings

WORKERS = 2  # requests in flight to the Atlas API (48 at once once took the API down)


# --- number formatting (pt-BR) -----------------------------------------------------------------------------------------
def _dec(v: float, nd: int) -> str:
    s = f"{v:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-2] if nd and s.endswith(",0") else s


def big(v: float) -> str:
    """214_211_951 -> '214 milhões'; 2.3e12 -> '2,3 trilhões'; below a thousand: the number itself."""
    for div, one, many in ((1e12, "trilhão", "trilhões"), (1e9, "bilhão", "bilhões"), (1e6, "milhão", "milhões"), (1e3, "mil", "mil")):
        if abs(v) >= div:
            txt = _dec(v / div, 0 if v / div >= 100 else 1)
            return f"{txt} {one if txt == '1' else many}"
    return _dec(v, 0)


def pct(v: float) -> str:
    return f"{_dec(v, 1)}%"


# --- facts -------------------------------------------------------------------------------------------------------------
def _get(client: httpx.Client, base: str, path: str) -> Any:
    r = client.get(base + path)
    return r.json() if r.status_code == 200 else None


def facts_for(client: httpx.Client, base: str, iso2: str) -> dict[str, Any] | None:
    """Facts from the Atlas API keyed for the formula; None when the country itself is missing."""
    c = _get(client, base, f"/v1/countries/{iso2}")
    if not c:
        return None
    ind: dict[str, dict[str, Any]] = {}
    sources = {s["id"] for s in c.get("sources") or []}
    prof = _get(client, base, f"/v1/countries/{iso2}/profile") or {}
    for g in prof.get("groups", []):
        for i in g["indicators"]:
            ind[i["id"]] = {"value": i["value"], "year": i["year"], "median": (i.get("world") or {}).get("median")}
    sources |= {s["id"] for s in prof.get("sources") or []}
    eco = _get(client, base, f"/v1/countries/{iso2}/economy") or {}
    for i in eco.get("indicators", []):
        if i.get("value") is not None and i["id"] not in ind:
            ind[i["id"]] = {"value": i["value"], "year": i["year"], "median": None}
    sources |= {s["id"] for s in eco.get("sources") or []}
    hist = _get(client, base, f"/v1/countries/{iso2}/history") or {}
    sources |= {s["id"] for s in hist.get("sources") or []}
    leaders = [x for x in (_get(client, base, f"/v1/countries/{iso2}/leaders") or {}).get("items", []) if not x.get("end")]
    if leaders:
        sources.add("wikidata")
    return {"name": c["name"], "region": c.get("region"), "capital": c.get("capital"), "area": c.get("area_km2"),
            "population": c.get("population"), "history": hist.get("summary"), "leaders": leaders, "ind": ind,
            "sources": sorted(sources)}


# --- the formula -------------------------------------------------------------------------------------------------------
def first_sentence(text: str | None) -> str | None:
    if not text:
        return None
    text = re.sub(r"\s*\([^()]*:[^()]*\)", "", text)  # "(japonês: 日本の歴史 ...)", "(em inglês: ...)": noise in a summary
    m = re.search(r"^(.{40,400}?[.!?])(?:\s|$)", text.strip().replace("\n", " "))
    return m.group(1) if m else None


def _vs(i: dict[str, Any], fmt: Callable[[float], str]) -> str:
    """', acima da mediana mundial (0,762)' when the world median is known."""
    m = i.get("median")
    if m is None or i["value"] == m:
        return ""
    return f", {'acima' if i['value'] > m else 'abaixo'} da mediana mundial ({fmt(m)})"


def _count(v: float, unit: str) -> str:
    return f"{big(v)} de {unit}" if v >= 1e6 else f"{_dec(v, 0)} {unit}"


def template(f: dict[str, Any]) -> dict[str, str]:
    """The formula: fixed sentences, each one only when its facts exist."""
    ind = f["ind"]
    s = [f"{f['name']} fica {'na ' + f['region'] if f.get('region') else 'no mapa'}" + (f", com capital em {f['capital']}." if f.get("capital") else ".")]
    size = []
    if f.get("area"):
        size.append(_count(f["area"], "km²"))
    if pop := f.get("population"):
        size.append(_count(pop["value"], "habitantes") + (f" ({pop['year']})" if pop.get("year") else ""))
    if size:
        s.append("Tem " + " e ".join(size) + ".")
    if hs := first_sentence(f.get("history")):
        s.append(hs)
    eco = []
    if g := ind.get("NY.GDP.PCAP.PP.CD"):
        eco.append(f"o PIB per capita (PPC) é de US$ {big(g['value'])} ({g['year']})")
    if h := ind.get("HDR.HDI"):
        eco.append(f"o IDH é {_dec(h['value'], 3)} ({h['year']}{_vs(h, lambda v: _dec(v, 3))})")
    if le := ind.get("SP.DYN.LE00.IN"):
        eco.append(f"a expectativa de vida é de {_dec(le['value'], 0)} anos ({le['year']})")
    if eco:
        s.append(eco[0][0].upper() + eco[0][1:] + "".join("; " + e for e in eco[1:]) + ".")
    now = []
    if f["leaders"]:
        who = []
        for x in f["leaders"][:2]:
            party = (x.get("party") or {}).get("name")
            who.append(f"{x.get('office') or 'governante'}: {x['name']}" + (f" ({party})" if party and party != "sem partido" else "")
                       + (f", desde {x['start'][:4]}" if x.get("start") else ""))
        now.append("No governo: " + "; ".join(who) + ".")
    last = [(n, ind[k]) for k, n in (("NY.GDP.MKTP.KD.ZG", "crescimento do PIB"), ("FP.CPI.TOTL.ZG", "inflação"),
                                     ("SL.UEM.TOTL.ZS", "desemprego")) if k in ind]
    if last:
        now.append("Dados mais recentes: " + ", ".join(f"{n} de {pct(i['value'])} ({i['year']})" for n, i in last) + ".")
    return {"tldr": " ".join(s), "now": " ".join(now)}


def run() -> None:
    s = get_etl_settings()
    base = (os.environ.get("ATLAS_API_URL") or "https://atlas-api.fastapicloud.dev").rstrip("/")
    only = [a for a in sys.argv[2:] if re.fullmatch(r"[A-Z]{2}", a)]
    with httpx.Client(timeout=60) as client:
        isos = only or sorted(x["iso2"] for x in client.get(base + "/v1/countries").json()["items"])

        def one(iso2: str) -> tuple[str, dict[str, Any] | None]:
            facts = facts_for(client, base, iso2)
            if not facts:
                return iso2, None
            return iso2, {**template(facts), "method": "template",
                          "generated_at": datetime.now(UTC).isoformat(), "source_ids": facts["sources"]}

        t0 = time.time()
        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(one, isos))
    payload: dict[str, Any] = {"source": {"id": "atlas-summary", "title": "Resumo montado pelo Atlas a partir dos próprios dados (fórmula fixa)",
                          "url": None, "license": None, "retrieved_at": datetime.now(UTC).isoformat()},
               "countries": {iso2: item for iso2, item in results if item}}
    s.out_dir.mkdir(parents=True, exist_ok=True)
    name = "summaries.json" if not only else "summaries_sample.json"
    (s.out_dir / name).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote data_out/{name}: {len(payload['countries'])}/{len(isos)} countries in {time.time() - t0:.0f}s")
