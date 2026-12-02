"""spec 045 (contract v1.17): guided explorations, written by import-content (content/explorations.yaml)."""
from fastapi import APIRouter

from atlas_api.core.deps import DbSession
from atlas_api.core.errors import NotFoundError
from atlas_api.queries.explorations import get_exploration, list_explorations
from atlas_api.schemas import Exploration, ExplorationList

router = APIRouter(prefix="/explorations", tags=["explorations"])


@router.get("")
def explorations(db: DbSession) -> ExplorationList:
    return ExplorationList(items=list_explorations(db))


@router.get("/{exploration_id}")
def exploration(db: DbSession, exploration_id: str) -> Exploration:
    found = get_exploration(db, exploration_id)
    if found is None:
        raise NotFoundError(f"Unknown exploration {exploration_id}")
    return found
