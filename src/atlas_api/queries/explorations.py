"""Queries behind the guided explorations (spec 045): GET /v1/explorations and GET /v1/explorations/{id}."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from atlas_api.db.models import Exploration as ExplorationRow
from atlas_api.db.models import Meta
from atlas_api.schemas import Exploration, ExplorationStep, ExplorationSummary, Source


def list_explorations(s: Session) -> list[ExplorationSummary]:
    rows = s.execute(select(ExplorationRow.id, ExplorationRow.question).order_by(ExplorationRow.ord))
    return [ExplorationSummary(id=row_id, question=question) for row_id, question in rows]


def get_exploration(s: Session, exploration_id: str) -> Exploration | None:
    row = s.get(ExplorationRow, exploration_id)
    if row is None:
        return None
    # The text changes only with import-content, whose run time is meta.generated_at.
    imported_at = s.get(Meta, "generated_at")
    return Exploration(
        id=row.id, question=row.question,
        steps=[ExplorationStep.model_validate(step) for step in row.steps],
        sources=[Source.model_validate(src) for src in row.sources],
        updated_at=imported_at.value if imported_at else "1970-01-01T00:00:00Z",
    )
