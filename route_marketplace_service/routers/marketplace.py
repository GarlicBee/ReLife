"""Read APIs: marketplace listing, single listing (buyer gallery), and status poll."""
from fastapi import APIRouter, HTTPException, Query

from ..services import listing_store

router = APIRouter(tags=["marketplace"])


@router.get("/marketplace")
def get_marketplace(
    lat: float = Query(..., description="Buyer latitude"),
    lng: float = Query(..., description="Buyer longitude"),
):
    """Resale listings only, distance computed + sorted nearest-first, with thumbnails."""
    return listing_store.get_marketplace(lat, lng)


@router.get("/listing/status/{listing_id}")
def get_listing_status(listing_id: str):
    """Frontend polls this: 'processing' until the listing is persisted."""
    return listing_store.get_status(listing_id)


@router.get("/listing/{listing_id}")
def get_listing(listing_id: str):
    """Full listing INCLUDING all proof assets (buyer gallery)."""
    listing = listing_store.get_listing(listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return listing
