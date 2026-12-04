"""spec 048: who produces/sells what. A curated list of HS4 products -> data_out/product_flows.json: world total, top 15 exporters,
top 15 importers and top 30 exporter -> importer flows per product, from a pass over the BACI CSV already cached by `etl baci`
(same file, same licence Etalab 2.0, same MDIC/Secex labels; see etl/baci/pipeline.py for the quotes). Nothing is downloaded here.
A separate command (not part of `etl baci`) so the trade tables are not rebuilt when only this list changes.
"""
import csv
import io
import json
import re
import zipfile
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from etl.baci import pipeline as baci
from etl.settings import get_etl_settings

SIDE_TOP = 15
FLOWS_TOP = 30
# (HS4 in the 2022 nomenclature, simple category). Judgement calls: lithium (2825/2836 are broad chemical headings that hold
# many other products), 2844 (radioactive, sensitive) and anything else ambiguous are left out on purpose.
PRODUCTS: list[tuple[str, str]] = [
    ("2709", "Energia"), ("2710", "Energia"), ("2711", "Energia"), ("2701", "Energia"),
    ("2601", "Minérios"), ("2603", "Minérios"), ("7403", "Minérios"), ("7108", "Minérios"), ("7601", "Minérios"),
    ("1201", "Agricultura"), ("1001", "Agricultura"), ("1005", "Agricultura"), ("0901", "Agricultura"),
    ("1701", "Agricultura"), ("0201", "Agricultura"), ("0207", "Agricultura"), ("3102", "Agricultura"), ("3104", "Agricultura"),
    ("8542", "Tecnologia"), ("8517", "Tecnologia"), ("8507", "Tecnologia"), ("8471", "Tecnologia"), ("8802", "Tecnologia"),
    ("8703", "Indústria"), ("3004", "Indústria"), ("7201", "Indústria"),
]


def _side(d: dict[str, float], total: float) -> list[dict[str, Any]]:
    best = sorted(((k, v) for k, v in d.items() if k), key=lambda kv: (-kv[1], kv[0]))[:SIDE_TOP]
    return [{"iso2": k, "value_usd": round(v * 1000, 0), "share": round(v / total, 4)} for k, v in best]


def aggregate(lines: Any, iso: dict[str, str], labels: dict[str, str]) -> dict[str, dict[str, Any]]:
    """`lines`: csv rows t,i,j,k,v (header first), thousand USD. Totals count every code (unmapped "nes" groups too);
    exporters, importers and flows list only countries with an ISO2 (and never a country with itself)."""
    wanted = dict(PRODUCTS)
    missing = [hs for hs in wanted if hs not in labels]
    if missing:
        raise SystemExit(f"HS4 codes without a pt-BR heading (we never invent one): {missing}")
    total: dict[str, float] = defaultdict(float)
    exp: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    imp: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    flows: dict[str, dict[tuple[str, str], float]] = defaultdict(lambda: defaultdict(float))
    it = iter(lines)
    head = next(it)
    ci, cj, ck, cv = (head.index(c) for c in ("i", "j", "k", "v"))
    for row in it:
        hs = row[ck].zfill(6)[:4]
        if hs not in wanted:
            continue
        v = float(row[cv])
        a, b = iso.get(row[ci], ""), iso.get(row[cj], "")
        total[hs] += v
        exp[hs][a] += v
        imp[hs][b] += v
        if a and b and a != b:
            flows[hs][a, b] += v
    out = {}
    for hs, cat in PRODUCTS:
        if total[hs] <= 0:
            raise SystemExit(f"no trade for {hs} in the BACI file")
        top = sorted(flows[hs].items(), key=lambda kv: (-kv[1], kv[0]))[:FLOWS_TOP]
        out[hs] = {"label": labels[hs], "category": cat, "total_usd": round(total[hs] * 1000, 0),
                   "exporters": _side(exp[hs], total[hs]), "importers": _side(imp[hs], total[hs]),
                   "flows": [{"exporter": a, "importer": b, "value_usd": round(v * 1000, 0)} for (a, b), v in top]}
    return out


def run() -> None:
    s = get_etl_settings()
    zf, ncm = s.cache_dir / "baci" / baci.ZIP_URL.rsplit("/", 1)[-1], s.cache_dir / "mdic" / "NCM_SH.csv"
    if not (zf.exists() and ncm.exists()):
        raise SystemExit("run `etl baci` first: this command only reads its cache (etl_cache/baci, etl_cache/mdic)")
    with ncm.open(encoding="latin-1", newline="") as fh:
        labels = baci.sh4_labels(list(csv.DictReader(fh, delimiter=";")))
    with zipfile.ZipFile(zf) as z:
        years = {int(m.group(1)): n for n in z.namelist() if (m := re.fullmatch(r"BACI_HS22_Y(\d{4})_V\d+\.csv", n))}
        year = max(years)
        with z.open(f"country_codes_V{baci.VERSION}.csv") as fh:
            iso = baci.country_iso2(list(csv.DictReader(io.TextIOWrapper(fh, "utf-8"))))
        with z.open(years[year]) as fh:
            products = aggregate(csv.reader(io.TextIOWrapper(fh, "utf-8", newline="")), iso, labels)
    retrieved = datetime.fromtimestamp(zf.stat().st_mtime, UTC)
    payload = {"sources": baci.SOURCES, "retrieved_at": retrieved.isoformat(), "year": year, "products": products}
    (s.out_dir / "product_flows.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote data_out/product_flows.json: {year}, {len(products)} products")
