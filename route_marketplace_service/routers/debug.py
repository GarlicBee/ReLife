"""Debug API: force a listing's match window to expire (demo warehouse escalation)
and ingest an event without a running broker.

Lets us show the fallback path without waiting 48-72h, and test the full consumer
pipeline (validate -> route -> price -> credits -> persist) without RabbitMQ.
"""
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException

from ..consumer import event_handler
from ..services import listing_store, match_window

router = APIRouter(tags=["debug"])

_INGEST_EXAMPLE = {
    "event_type": "HEALTH_CARD_CREATED",
    "seller": {"seller_id": "client_1", "name": "Client 1",
               "location": {"area": "Koramangala", "lat": 12.9352, "lng": 77.6245}},
    "product": {"listing_id": "rl_demo_001", "name": "Nike Running Shoes",
                "category": "shoes", "original_price": 3499},
    "health_card": {"quality_score": 76, "grade": "B", "usable": True, "repairable": True},
    "proof_assets": [{"step_id": "front_top_view",
                      "image_url": "http://localhost:8001/static/proofs/rl_demo_001/front.jpg",
                      "verified": True}],
}


@router.post("/debug/ingest")
def debug_ingest(event: Dict[str, Any] = Body(..., example=_INGEST_EXAMPLE)):
    """Simulate a RabbitMQ HEALTH_CARD_CREATED delivery WITHOUT a broker.

    Paste the exact event JSON body (byte-for-byte the same as the broker message).
    This runs the identical pipeline the consumer callback uses, so it persists a
    real listing to whatever store is active (Atlas or in-memory fallback).
    """
    try:
        doc = event_handler.process_event(event)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Could not process event: {exc}")

    return {"ingested": True, "listing": listing_store.serialize_listing(doc)}


@router.post("/listing/{listing_id}/expire")
def expire_listing(listing_id: str):
    listing = listing_store.get_listing(listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")

    result = match_window.expire(listing)
    listing_store.update_listing(listing_id, {
        "route.type": result["type"],
        "route.why": result["why"],
        "status": "escalated",
    })

    return {
        "listing_id": listing_id,
        "escalated_to": result["type"],
        "why": result["why"],
        "status": "escalated",
    }
