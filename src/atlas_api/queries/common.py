"""Converters from ORM rows to contract models, shared by every query module."""

from datetime import UTC, datetime

from atlas_api.db.models import Event, Polity, Source
from atlas_api.schemas import Event as EventOut
from atlas_api.schemas import Politics
from atlas_api.schemas import Source as SourceOut


def _ts(dt: datetime | None) -> str | None:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z") if dt else None


def _source(s: Source) -> SourceOut:
    return SourceOut(id=s.id, title=s.title, url=s.url, license=s.license,
                     retrieved_at=_ts(s.retrieved_at))


def _event(e: Event) -> EventOut:
    return EventOut(id=e.id, year_start=e.year_start, year_end=e.year_end, precision=e.precision,
                    title=e.title, summary=e.summary, kind=e.kind,
                    source_ids=sorted(s.id for s in e.sources))


def _politics(p: Polity) -> Politics | None:
    if not (p.politics_system or p.politics_note or p.politics_updated_at):
        return None
    return Politics(system=p.politics_system, note=p.politics_note, updated_at=_ts(p.politics_updated_at))
