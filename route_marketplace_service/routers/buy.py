"""Buy API: mark a listing sold and create an order."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from ..schemas.business import BuyRequest
from ..services import listing_store

router = APIRouter(tags=["buy"])


@router.post("/buy")
def buy(req: BuyRequest):
    listing = listing_store.get_listing(req.listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.get("status") == "sold":
        raise HTTPException(status_code=409, detail="Listing already sold")

    seller_payout = listing["pricing"]["seller_payout"]
    buyer_credits = listing["green_credits"]["buyer"]
    seller_name = (listing.get("seller") or {}).get("name", "Seller")

    order_id = "ord_" + uuid.uuid4().hex[:12]
    pickup = {"from": f"Seller ({seller_name})", "eta": "Today, 2 hrs"}
    delivery = {"to": "You", "eta": "Tomorrow"}

    listing_store.mark_sold(req.listing_id)
    listing_store.create_order({
        "_id": order_id,
        "listing_id": req.listing_id,
        "buyer_id": req.buyer_id,
        "seller_payout": seller_payout,
        "buyer_credits": buyer_credits,
        "pickup": pickup,
        "delivery": delivery,
        "created_at": datetime.now(timezone.utc),
    })

    return {
        "order_id": order_id,
        "status": "confirmed",
        "pickup": pickup,
        "delivery": delivery,
        "seller_payout": seller_payout,
        "buyer_credits": buyer_credits,
    }
