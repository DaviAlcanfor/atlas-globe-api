"""spec 048: product aggregation (offline, tiny CSV) + /v1/products on a sample import."""
import csv
import io
import json
from pathlib import Path

import pytest
from etl.baci import products
from etl.baci.pipeline import SOURCES
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from atlas_api.importer.facts import import_product_flows
from atlas_api.schemas import ProductDetail, ProductList

ISO = {"76": "BR", "156": "CN", "840": "US"}
LABELS = {hs: f"Rótulo {hs}" for hs, _ in products.PRODUCTS}
CSV = """t,i,j,k,v,q
2024,76,156,120110,600,1
2024,76,840,120190,300,1
2024,840,156,120110,100,1
2024,490,156,120110,50,1
2024,156,156,120110,40,1
2024,76,156,270900,9,1
"""


def test_aggregate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(products, "PRODUCTS", [("1201", "Agricultura")])
    p = products.aggregate(csv.reader(io.StringIO(CSV)), ISO, LABELS)["1201"]  # 2709 row ignored: not in the list
    assert p["total_usd"] == 1_090_000  # 490 (no ISO2) and CN -> CN count in the total
    assert p["exporters"][0] == {"iso2": "BR", "value_usd": 900_000, "share": round(900 / 1090, 4)}
    assert [x["iso2"] for x in p["exporters"]] == ["BR", "US", "CN"]  # 490 never listed
    assert [x["iso2"] for x in p["importers"]] == ["CN", "US"]
    assert p["flows"][0] == {"exporter": "BR", "importer": "CN", "value_usd": 600_000}
    assert len(p["flows"]) == 3  # no 490 flow, no CN -> CN
    with pytest.raises(SystemExit):
        products.aggregate(csv.reader(io.StringIO(CSV)), ISO, {})  # never invent a heading


def test_products_endpoint(api_client: TestClient, tmp_path: Path) -> None:
    f = tmp_path / "product_flows.json"
    f.write_text(json.dumps({"sources": SOURCES, "retrieved_at": "2026-12-04T00:00:00+00:00", "year": 2024, "products": {
        "1201": {"label": "Soja, mesmo triturada", "category": "Agricultura", "total_usd": 1000.0,
                 "exporters": [{"iso2": "BR", "value_usd": 600.0, "share": 0.6}],
                 "importers": [{"iso2": "CN", "value_usd": 700.0, "share": 0.7}],
                 "flows": [{"exporter": "BR", "importer": "CN", "value_usd": 500.0}]},
        "2709": {"label": "Óleos brutos", "category": "Energia", "total_usd": 10.0,
                 "exporters": [], "importers": [], "flows": []}}}), encoding="utf-8")
    eng = create_engine(api_client.app.state.test_url)  # type: ignore[attr-defined]
    with Session(eng) as s, s.begin():
        assert import_product_flows(s, f) == 2
    eng.dispose()
    lst = ProductList.model_validate(api_client.get("/v1/products").json())
    assert [(x.hs, x.category) for x in lst.items] == [("1201", "Agricultura"), ("2709", "Energia")]  # file order
    d = ProductDetail.model_validate(api_client.get("/v1/products/1201").json())
    assert (d.year, d.label, d.exporters[0].iso2, d.importers[0].iso2, d.flows[0].importer) == (2024, "Soja, mesmo triturada", "BR", "CN", "CN")
    assert {s.id for s in d.sources} == {"baci", "mdic-sh"}
    assert api_client.get("/v1/products/9999").status_code == 404
    assert api_client.get("/v1/products/abc").status_code == 422
