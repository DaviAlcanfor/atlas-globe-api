"""Queries behind opening a country: GET /v1/countries and GET /v1/countries/{iso2} (also used by the chat tools)."""

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from atlas_api.db.models import (
    Capital,
    CountryFacts,
    CountryLanguage,
    Event,
    GlossaryTerm,
    Organization,
    OrganizationMember,
    Polity,
    Source,
)
from atlas_api.domain.rules import has_content
from atlas_api.queries.common import _event, _politics, _source, _ts
from atlas_api.schemas import (
    CapitalCoord,
    Clues,
    CountryDetail,
    CountrySummary,
    Currency,
    Language,
    LanguageSpoken,
    Marker,
    Population,
    Speakers,
)

log = logging.getLogger("atlas_api")
MARKERS_FILE = Path("content/markers.yaml")


@lru_cache
def load_markers() -> dict[str, Marker]:
    if not MARKERS_FILE.exists():
        log.warning("%s not found: no micro-state markers will be served", MARKERS_FILE)
        return {}
    raw = yaml.safe_load(MARKERS_FILE.read_text(encoding="utf-8")) or {}
    return {str(k): Marker(lat=v["lat"], lng=v["lng"]) for k, v in raw.items()}


def list_countries(s: Session) -> list[CountrySummary]:
    event_counts = {pid: n for pid, n in s.execute(select(Event.polity_id, func.count()).group_by(Event.polity_id))}
    markers = load_markers()
    capitals = _capital_coords(s)
    rows = s.execute(
        select(Polity, CountryFacts)
        .outerjoin(CountryFacts, CountryFacts.iso2 == Polity.iso2)
        .where(Polity.iso2.is_not(None))
        .order_by(Polity.name, Polity.id)
    )
    return [
        CountrySummary(
            iso2=p.iso2 or "", polity_id=p.id, name=p.name,
            capital=f.capital if f else None, region=f.region if f else None, regime=_regime(p, f),
            has_content=has_content(p.summary, event_counts.get(p.id, 0)),
            marker=markers.get(p.iso2 or ""),
            regime_id=f.regime_id if f else None, capital_coords=capitals.get(p.iso2 or "", []),
        )
        for p, f in rows
    ]


def get_country(s: Session, iso2: str) -> CountryDetail | None:
    polity = s.scalar(
        select(Polity).where(Polity.iso2 == iso2)
        .options(selectinload(Polity.events).selectinload(Event.sources))
    )
    if polity is None:
        return None
    country_facts = s.get(CountryFacts, iso2)  # None when the facts import never reached this country

    sources_by_id: dict[str, Source] = {src.id: src for event in polity.events for src in event.sources}
    if country_facts and country_facts.source_id and (facts_source := s.get(Source, country_facts.source_id)):
        sources_by_id[facts_source.id] = facts_source

    wikidata_memberships = country_facts.memberships if country_facts else None
    return CountryDetail(
        iso2=iso2, polity_id=polity.id, name=polity.name, summary=polity.summary,
        regime=_regime(polity, country_facts),
        politics=_politics(polity),
        timeline=[_event(e) for e in polity.events],  # relationship is ordered by (year_start, id)
        memberships=_memberships(iso2, wikidata_memberships, _curated_memberships(s)),
        languages_spoken=_languages_spoken(s, iso2),
        sources=[_source(x) for _, x in sorted(sources_by_id.items())],
        updated_at=_ts(polity.updated_at) or "",
        **_facts_fields(country_facts),
    )


def _facts_fields(f: CountryFacts | None) -> dict[str, Any]:
    """The CountryDetail fields that come from country_facts. Without a facts row they are all null or empty."""
    if f is None:
        return {"official_name": None, "capital": None, "flag_url": None, "region": None, "languages": [],
                "currencies": [], "population": None, "area_km2": None, "regime_id": None, "clues": None}

    # A population is served only with the source that dated it.
    has_population = f.population is not None and f.source_id
    population = Population(value=f.population, year=f.population_year, source_id=f.source_id) if has_population else None
    return {
        "official_name": f.official_name, "capital": f.capital, "flag_url": f.flag_url, "region": f.region,
        # The contract needs a code for every language/currency; entries without one are dropped.
        "languages": [Language(code=x["code"], name=x["name"]) for x in f.languages or []
                      if x.get("code") and x.get("name")],
        "currencies": [Currency(code=x["code"], name=x["name"], symbol=x.get("symbol"))
                       for x in f.currencies or [] if x.get("code") and x.get("name")],
        "population": population, "area_km2": f.area_km2,
        "regime_id": f.regime_id, "clues": _clues(f),
    }


def country_exists(s: Session, iso2: str) -> bool:
    return s.scalar(select(Polity.id).where(Polity.iso2 == iso2)) is not None


# --- pieces of a country ----------------------------------------------------------------------


def _regime(p: Polity, f: CountryFacts | None) -> str | None:
    """Wikidata regime (spec 004) overrides the legacy, unverified seed text."""
    return f.regime if f and f.regime_id else p.regime


def _capital_coords(s: Session) -> dict[str, list[CapitalCoord]]:
    """iso2 -> every capital with coordinates (spec 019), in `capitals.ord` order."""
    out: dict[str, list[CapitalCoord]] = {}
    for c in s.scalars(select(Capital).where(Capital.lat.is_not(None), Capital.lng.is_not(None))
                       .order_by(Capital.iso2, Capital.ord)):
        out.setdefault(c.iso2, []).append(CapitalCoord(name=c.name, lat=c.lat or 0.0, lng=c.lng or 0.0))
    return out


def _clues(f: CountryFacts) -> Clues | None:
    if not (f.driving_side or f.calling_code or f.tld or f.plate_code or f.scripts):
        return None
    return Clues(driving_side=f.driving_side, calling_code=f.calling_code,
                 tld=f.tld, plate_code=f.plate_code, scripts=list(f.scripts or []))


def _languages_spoken(s: Session, iso2: str) -> list[LanguageSpoken]:
    return [
        LanguageSpoken(code=x.code, name=x.name, status=x.status, where=x.where,
                       speakers=Speakers(value=x.speakers, year=x.speakers_year)
                       if x.speakers is not None else None,
                       family=x.family, endangerment=x.endangerment, wikipedia_url=x.wikipedia_url)
        for x in s.scalars(select(CountryLanguage).where(CountryLanguage.iso2 == iso2)
                           .order_by(CountryLanguage.ord))
    ]


class CuratedMemberships(NamedTuple):
    """spec 032: content/organizations.yaml is the authority for every organization it lists."""
    managed_labels: set[str]  # organizations the curated list covers
    current_by_iso2: dict[str, set[str]]  # iso2 -> curated organizations it belongs to today


def _curated_memberships(s: Session) -> CuratedMemberships:
    managed = set(s.scalars(select(GlossaryTerm.label).join(Organization, Organization.id == GlossaryTerm.id)))
    by_iso: dict[str, set[str]] = {}
    for iso2, label in s.execute(select(OrganizationMember.iso2, GlossaryTerm.label)
                                 .join(GlossaryTerm, GlossaryTerm.id == OrganizationMember.org_id)
                                 .where(OrganizationMember.left.is_(None))):
        by_iso.setdefault(iso2, set()).add(label)
    return CuratedMemberships(managed, by_iso)


def _memberships(iso2: str, wikidata: list[str] | None, curated: CuratedMemberships) -> list[str]:
    """The curated list replaces Wikidata's for the same label, so a country that left (AE from OPEP) drops out."""
    kept_from_wikidata = {m for m in wikidata or [] if m not in curated.managed_labels}
    return sorted(kept_from_wikidata | curated.current_by_iso2.get(iso2, set()))
