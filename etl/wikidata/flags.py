"""Flag history ETL (spec 047): the flags each country has had, with period -> data_out/flag_history.json.

Wikidata (CC0 1.0; https://www.wikidata.org/wiki/Wikidata:Licensing read 2026-12-04: "all structured data in the main, property and
lexeme namespaces is made available under CC0"). Same endpoint/cache/politeness as leaders.py: batches of 50 countries (VALUES),
1 s pause, raw rows cached in etl_cache/wikidata/flags/<hash>.json (resumable: a cached batch is never refetched without --refresh).
  P41 (flag image) statements of the country, deprecated rank dropped; qualifiers P580 start / P582 end WITH their precision
  (pqv: wikibase:timePrecision); P2096 media legend (pt-br / pt) as label. No date on Wikidata = no date here, never inferred.
Commons: only the FILE NAME is stored (P41 value). The API builds `Special:FilePath/<name>` (image) and `File:<name>` (page);
no Commons API call and no licence claimed here: licence and author live on each file page (see the spec).
"""
import hashlib
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import yaml

from etl.settings import get_etl_settings
from etl.wikidata.leaders import _cached, _file
from etl.wikidata.pipeline import _qid, _v

BATCH = 50
QUERY = """SELECT ?c ?flag ?rank ?start ?startp ?end ?endp ?legend WHERE {{
 VALUES ?c {{ {ids} }}
 ?c p:P41 ?st. ?st ps:P41 ?flag; wikibase:rank ?rank. FILTER(?rank != wikibase:DeprecatedRank)
 OPTIONAL {{ ?st pqv:P580 ?sv. ?sv wikibase:timeValue ?start; wikibase:timePrecision ?startp }}
 OPTIONAL {{ ?st pqv:P582 ?ev. ?ev wikibase:timeValue ?end; wikibase:timePrecision ?endp }}
 OPTIONAL {{ ?st pq:P2096 ?legend. FILTER(LANG(?legend) IN ("pt-br", "pt")) }} }}"""
SOURCES = [
    {"id": "wikidata-flags", "title": "Wikidata (P41 flag image, qualifiers P580/P582)", "url": "https://www.wikidata.org/",
     "license": "CC0 1.0"},
    {"id": "commons-flags", "title": "Wikimedia Commons (flag files)", "url": "https://commons.wikimedia.org/",
     "license": "varies per file: see commons_page_url"},
]


def year_precision(v: str | None, prec: str | None) -> tuple[int | None, str | None]:
    """xsd:dateTime + Wikidata precision (9 year, 10 month, 11 day -> exact; 8 decade; 7 century) -> (year, Precision).
    Coarser than a century (or unparseable) = no date: we do not guess."""
    m = re.match(r"(\d+)-", v or "")  # BCE (leading "-") never happens for flags: no date, not a guessed numbering
    if not m or not prec:
        return None, None
    p = int(prec)
    if p < 7:
        return None, None
    y = int(m.group(1))
    if y <= 0:
        return None, None
    return y, "exact" if p >= 9 else "decade" if p == 8 else "century"


def build(rows: list[dict[str, Any]], iso_of: dict[str, str]) -> dict[str, list[dict[str, Any]]]:
    """Raw SPARQL rows -> ISO2 -> flags in order: dated by start year, then undated in the order of Wikidata's file names."""
    by: dict[str, dict[tuple[Any, ...], dict[str, Any]]] = {}
    for r in rows:
        iso = iso_of.get(_qid(_v(r, "c")) or "")
        name = _file(_v(r, "flag"))
        if not iso or not name:
            continue
        sy, sp = year_precision(_v(r, "start"), _v(r, "startp"))
        ey, ep = year_precision(_v(r, "end"), _v(r, "endp"))
        key = (name, sy, ey)
        cur = by.setdefault(iso, {}).setdefault(key, {
            "label": None, "image": name, "start_year": sy, "start_precision": sp, "end_year": ey, "end_precision": ep})
        legend = _v(r, "legend")
        if legend and (cur["label"] is None or r.get("legend", {}).get("xml:lang") == "pt-br"):
            cur["label"] = legend
    out: dict[str, list[dict[str, Any]]] = {}
    for iso, items in by.items():
        for x in items.values():
            x["label"] = x["label"] or re.sub(r"\.\w+$", "", x["image"]).replace("_", " ")  # no legend: the Commons file title
        out[iso] = sorted(items.values(), key=lambda x: (x["start_year"] is None, x["start_year"] or 0, x["end_year"] or 9999, x["image"]))
    return out


def run() -> None:
    s = get_etl_settings()
    only = [a for a in sys.argv[2:] if re.fullmatch(r"[A-Z]{2}", a)] or None
    iso_of: dict[str, str] = {}
    for p in sorted(Path("content/polities").glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        if d.get("iso2") and d.get("wikidata_qid") and (not only or d["iso2"] in only):
            iso_of[d["wikidata_qid"]] = d["iso2"]
    qids = sorted(iso_of)
    cache = s.cache_dir / "wikidata" / "flags"
    rows: list[dict[str, Any]] = []
    # generic User-Agent by owner decision (no contact); Accept-Encoding because WDQS answers 429 to bare Accept requests
    with httpx.Client(headers={"User-Agent": "atlas-etl/1.0", "Accept": "application/sparql-results+json",
                               "Accept-Encoding": "gzip, deflate"}, timeout=70) as client:
        for i in range(0, len(qids), BATCH):
            chunk = qids[i:i + BATCH]
            ids = " ".join(f"wd:{q}" for q in chunk)
            f = cache / f"{hashlib.sha1(ids.encode()).hexdigest()[:10]}.json"
            rows += _cached(client, f, QUERY.format(ids=ids), "--refresh" in sys.argv)
    flags = build(rows, iso_of)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    s.out_dir.mkdir(parents=True, exist_ok=True)
    (s.out_dir / "flag_history.json").write_text(json.dumps(
        {"sources": [{**x, "retrieved_at": now} for x in SOURCES], "items": flags}, ensure_ascii=False, indent=1), encoding="utf-8")
    n = sum(len(v) for v in flags.values())
    dated = sum(1 for v in flags.values() if sum(x["start_year"] is not None or x["end_year"] is not None for x in v) >= 2)
    print(f"wrote data_out/flag_history.json: {n} flags, {len(flags)}/{len(qids)} countries with P41")
    print(f"  countries with >=2 dated flags: {dated}")
    print(f"  flags with start or end: {sum(x['start_year'] is not None or x['end_year'] is not None for v in flags.values() for x in v)}/{n}")
