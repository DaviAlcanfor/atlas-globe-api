"""spec 045 (contract v1.17): guided explorations, editorial text with a source per section."""
from typing import Literal

from pydantic import BaseModel

from atlas_api.schemas.common import Source


class ExplorationSummary(BaseModel):
    id: str
    question: str


class ExplorationList(BaseModel):
    items: list[ExplorationSummary]


class ExplorationSection(BaseModel):
    text: str
    source_ids: list[str]


class ExplorationView(BaseModel):
    lat: float
    lng: float
    altitude: float


class ExplorationStep(BaseModel):
    title: str
    year: int | None  # null = the present
    entity: str | None  # past: `name_en` of the snapshot feature
    layer: Literal["content", "regime", "flags", "geoguessr", "ranking"] | None
    rank: str | None
    country: str | None
    view: ExplorationView
    sections: list[ExplorationSection]
    look: str


class Exploration(BaseModel):
    id: str
    question: str
    steps: list[ExplorationStep]
    sources: list[Source]
    updated_at: str
