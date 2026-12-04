"""spec 048 (CR-022 proposal): curated products and who exports/imports them (BACI, HS 2022, 4 digits)."""
from pydantic import BaseModel

from atlas_api.schemas.common import Source


class ProductSummary(BaseModel):
    hs: str  # HS 4 digits (HS 2022)
    label: str  # pt-BR heading, verbatim from MDIC/Secex NCM_SH (CC BY-ND 3.0: never reworded)
    category: str  # Energia | Minérios | Agricultura | Tecnologia | Indústria


class ProductList(BaseModel):
    items: list[ProductSummary]  # curation order


class ProductCountry(BaseModel):
    iso2: str
    value_usd: float
    share: float  # of the world total of the product, 0..1


class ProductFlowItem(BaseModel):
    exporter: str
    importer: str
    value_usd: float


class ProductDetail(ProductSummary):
    year: int
    total_usd: float  # world trade of the product, every BACI country code included (also those without ISO2)
    exporters: list[ProductCountry]  # up to 15, by value
    importers: list[ProductCountry]  # up to 15, by value
    flows: list[ProductFlowItem]  # up to 30 exporter -> importer pairs, by value
    sources: list[Source]
