"""spec 047: flag history. build() on recorded WDQS rows (no network) + the endpoint on a sample import."""
import json
from pathlib import Path

from etl.wikidata.flags import SOURCES, build, year_precision
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from atlas_api.importer.facts import import_flag_history
from atlas_api.schemas import CountryFlags

RAW = json.loads(Path("tests/fixtures/flags_sample.json").read_text(encoding="utf-8"))["rows"]
ISO = {"Q155": "BR", "Q43": "TR"}


def test_year_precision() -> None:
    assert year_precision("1889-11-15T00:00:00Z", "11") == (1889, "exact")
    assert year_precision("1810-01-01T00:00:00Z", "8") == (1810, "decade")
    assert year_precision("1700-01-01T00:00:00Z", "7") == (1700, "century")
    assert year_precision("1000-01-01T00:00:00Z", "6") == (None, None)  # millennium: no date, not a guess
    assert year_precision(None, None) == (None, None)


def test_build() -> None:
    out = build(RAW, ISO)
    br = out["BR"]
    assert [x["start_year"] for x in br[:6]] == [1810, 1889, 1889, 1960, 1968, 1992]  # dated first, by start
    assert br[0]["label"] == "Bandeira de teste"  # pt legend wins
    assert br[1]["label"] == "Flag of Brazil (November 1889)"  # else the Commons file title
    assert br[-1]["start_year"] is None and br[-2]["start_year"] is None  # undated stay undated (1822-1853, 1853-1889)
    assert br[5]["end_year"] is None  # current flag
    assert out["TR"][0]["image"] == "Flag of Turkey.svg" and out["TR"][0]["start_year"] is None


def test_flags_endpoint(api_client: TestClient, tmp_path: Path) -> None:
    f = tmp_path / "flag_history.json"
    f.write_text(json.dumps({"sources": [{**x, "retrieved_at": "2026-12-04T00:00:00+00:00"} for x in SOURCES],
                             "items": build(RAW, ISO)}), encoding="utf-8")
    eng = create_engine(api_client.app.state.test_url)  # type: ignore[attr-defined]
    with Session(eng) as s, s.begin():
        assert import_flag_history(s, f) == 9
    eng.dispose()
    br = CountryFlags.model_validate(api_client.get("/v1/countries/BR/flags").json())
    assert len(br.items) == 8 and {s.id for s in br.sources} == {"wikidata-flags", "commons-flags"}
    cur = br.items[5]
    assert (cur.start_year, cur.end_year, cur.start_precision) == (1992, None, "exact")
    assert cur.image_url == "https://commons.wikimedia.org/wiki/Special:FilePath/Flag_of_Brazil.svg"
    assert cur.commons_page_url == "https://commons.wikimedia.org/wiki/File:Flag_of_Brazil.svg"
    uy = api_client.get("/v1/countries/UY/flags").json()
    assert uy == {"items": [], "sources": []}
    assert api_client.get("/v1/countries/ZZ/flags").status_code == 404
