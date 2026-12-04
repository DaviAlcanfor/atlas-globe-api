"""spec 048 (contract v1.20): curated products and who exports/imports them, written by import-product-flows."""
from typing import Annotated

from fastapi import APIRouter, Path

from atlas_api import queries
from atlas_api.core.deps import DbSession
from atlas_api.core.errors import NotFoundError
from atlas_api.schemas import ProductDetail, ProductList

router = APIRouter(prefix="/products", tags=["products"])


@router.get("")
def products(db: DbSession) -> ProductList:
    return queries.list_products(db)


@router.get("/{hs}")
def product(db: DbSession, hs: Annotated[str, Path(pattern=r"^\d{4}$")]) -> ProductDetail:
    found = queries.get_product(db, hs)
    if found is None:
        raise NotFoundError(f"{hs} is not in the curated product list")
    return found
