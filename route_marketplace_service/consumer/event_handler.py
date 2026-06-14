"""Turn a HEALTH_CARD_CREATED event into a persisted marketplace listing.

Kept FAST (no sleeps) so a listing resolves in ~1-2s. The same builder is reused
for startup seeding so seed data and live data are produced identically.
"""
import logging
from datetime import datetime, timezone

from ..data import dummy
from ..schemas.business import HealthCardCreatedEvent
from ..services import (
    credits_engine,
    listing_store,
    match_window,
    pricing_engine,
    route_engine,
)

log = logging.getLogger("relife.handler")

# Route type -> stored status. Only resale routes are buyer-visible ("listed").
STATUS_BY_ROUTE = {
    "Premium ReLife Resale": "listed",
    "Value ReLife Resale": "listed",
    "Donate": "donate",
    "Refurbish": "refurbish",
    "Recycle": "recycle",
}


def _now():
    return datetime.now(timezone.utc)


def build_listing_doc(event: HealthCardCreatedEvent, distance_km: float) -> dict:
    """Run an event through all engines and return the full listing document."""
    seller = event.seller.model_dump()
    product = event.product.model_dump()
    health_card = event.health_card.model_dump()
    proof_assets = event.proof_assets  # raw dicts, all preserved verbatim

    route = route_engine.decide(health_card, product)
    pricing = pricing_engine.quote(route["resale_value"], distance_km)
    credits = credits_engine.calc(route["type"], distance_km)
    window = match_window.assign(route["type"])
    status = STATUS_BY_ROUTE.get(route["type"], "listed")

    return {
        "_id": product["listing_id"],
        "seller": seller,
        "product": product,
        "health_card": health_card,
        "proof_assets": proof_assets,
        "route": route,
        "pricing": pricing,
        "green_credits": credits,
        "distance_km": round(distance_km, 2),
        "status": status,
        "match_deadline": window["deadline"],
        "match_window": window,
        "created_at": _now(),
    }


def process_event(raw_event: dict) -> dict:
    """Validate, route, price, credit, window, and persist a listing."""
    event = HealthCardCreatedEvent(**raw_event)

    if event.distance_km is not None:
        distance_km = float(event.distance_km)
    else:
        loc = event.seller.location
        buyer = dummy.DEMO_BUYER_LOCATION
        distance_km = listing_store.haversine(loc.lat, loc.lng, buyer["lat"], buyer["lng"])

    doc = build_listing_doc(event, distance_km)
    listing_store.create_listing(doc)
    log.info(
        "listing %s -> %s (status=%s, %.2f km)",
        doc["_id"], doc["route"]["type"], doc["status"], distance_km,
    )
    return doc
