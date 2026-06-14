"""Pydantic v2 models for incoming events and API request bodies.

Models are lenient (extra="allow") so an upstream service can add fields without
breaking us. proof_assets is kept as a list of raw dicts so all 7 assets are
preserved verbatim.
"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Location(BaseModel):
    model_config = ConfigDict(extra="allow")
    lat: float
    lng: float


class Seller(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: Optional[str] = None
    name: str = "Seller"
    location: Location


class Product(BaseModel):
    model_config = ConfigDict(extra="allow")
    listing_id: str
    name: str = "Item"
    category: Optional[str] = None
    original_price: float = 0


class HealthCard(BaseModel):
    model_config = ConfigDict(extra="allow")
    usable: bool = False
    repairable: bool = False
    quality_score: int = 0
    grade: str = "D"


class HealthCardCreatedEvent(BaseModel):
    """The HEALTH_CARD_CREATED event we consume from RabbitMQ."""
    model_config = ConfigDict(extra="allow")

    event: Optional[str] = None
    seller: Seller
    product: Product
    health_card: HealthCard
    # Raw dicts -> all 7 proof assets preserved exactly as sent.
    proof_assets: List[Dict[str, Any]] = Field(default_factory=list)
    # Optional override; if absent we compute haversine to the demo buyer.
    distance_km: Optional[float] = None


class BuyRequest(BaseModel):
    listing_id: str
    buyer_id: str
