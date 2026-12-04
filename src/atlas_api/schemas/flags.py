"""spec 047 (CR-021 proposal): flag history of a country (Wikidata P41 + qualifiers, files on Wikimedia Commons)."""
from pydantic import BaseModel

from atlas_api.schemas.common import Precision, Source


class FlagPeriod(BaseModel):
    label: str  # Wikidata media legend in pt when it exists, else the Commons file title
    start_year: int | None  # null = Wikidata has no start date (never inferred)
    start_precision: Precision | None
    end_year: int | None  # null = no end date (still in use, or unknown when start_year is null too)
    end_precision: Precision | None
    image_url: str  # https://commons.wikimedia.org/wiki/Special:FilePath/<file>; add ?width=640 for a PNG thumbnail
    commons_page_url: str  # file page: licence and author of THIS file live there


class CountryFlags(BaseModel):
    items: list[FlagPeriod]  # dated ones by start_year, then the undated ones
    sources: list[Source]
