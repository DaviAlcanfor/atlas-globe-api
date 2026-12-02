"""spec 045 (contract v1.17): guided explorations, content validation (offline) and the endpoints."""
import copy
from pathlib import Path

from fastapi.testclient import TestClient

from atlas_api.importer.content import load_content, validate
from atlas_api.schemas import Exploration, ExplorationList

CONTENT = load_content(Path("content"))


def _problems(edit) -> list[str]:  # type: ignore[no-untyped-def]
    content = copy.deepcopy(CONTENT)
    edit(content["explorations"])
    return [p for p in validate(content) if p.startswith("explorations")]


def test_curated_explorations_are_valid() -> None:
    assert _problems(lambda exps: None) == []


def test_nothing_is_published_without_a_source() -> None:
    def drop_source(exps):  # type: ignore[no-untyped-def]
        exps[0]["steps"][0]["sections"][0]["source_ids"] = []
    assert any("source_ids" in p for p in _problems(drop_source))

    def undeclared(exps):  # type: ignore[no-untyped-def]
        exps[0]["steps"][0]["sections"][0]["source_ids"] = ["not-declared"]
    assert any("source_ids" in p for p in _problems(undeclared))


def test_present_steps_quote_no_numbers_and_name_real_countries() -> None:
    def number(exps):  # type: ignore[no-untyped-def]
        exps[1]["steps"][0]["sections"][0]["text"] += " São 99% das exportações."
    assert any("quotes no numbers" in p for p in _problems(number))

    def unknown(exps):  # type: ignore[no-untyped-def]
        exps[1]["steps"][1]["country"] = "ZZ"
    assert any("unknown country" in p for p in _problems(unknown))


def test_endpoints(api_client: TestClient) -> None:
    listed = ExplorationList.model_validate(api_client.get("/v1/explorations").json())
    assert [e.id for e in listed.items] == ["europa-1914", "economia-petroleo", "brasil-china"]  # curation order

    r = api_client.get("/v1/explorations/europa-1914")
    assert r.status_code == 200 and "etag" in r.headers
    europe = Exploration.model_validate(r.json())
    declared = {s.id for s in europe.sources}
    assert [s.year for s in europe.steps] == [1914, 1920, 1920] and europe.steps[0].entity == "Austria-Hungary"
    assert all(sec.source_ids and set(sec.source_ids) <= declared for st in europe.steps for sec in st.sections)

    oil = Exploration.model_validate(api_client.get("/v1/explorations/economia-petroleo").json())
    assert oil.steps[0].layer == "ranking" and oil.steps[0].rank == "TX.VAL.FUEL.ZS.UN" and oil.steps[1].country == "SA"

    assert api_client.get("/v1/explorations/nao-existe").status_code == 404
