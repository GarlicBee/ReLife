"""Persistence for listings + orders.

Backed by MongoDB Atlas (sync pymongo). If Atlas is unreachable at startup we
flip USE_MEMORY_FALLBACK and serve from an in-memory dict with identical function
signatures, so the demo survives a flaky network.

Collections:
  listings  -> _id = listing_id (string), full listing document
  orders    -> _id = order_id, order document
"""
import logging
from datetime import datetime
from math import asin, cos, radians, sin, sqrt

log = logging.getLogger("relife.store")

# Buyer-visible routes (everything else stays in Mongo but off the marketplace).
RESALE_TYPES = ["Premium ReLife Resale", "Value ReLife Resale"]

# --- store state ---
USE_MEMORY_FALLBACK = True
_db = None
_mem_listings: dict = {}
_mem_orders: dict = {}


def use_mongo(db) -> None:
    """Switch to Atlas and ensure idempotent indexes."""
    global _db, USE_MEMORY_FALLBACK
    _db = db
    USE_MEMORY_FALLBACK = False
    db.listings.create_index("status")
    db.orders.create_index("listing_id")
    log.info("listing_store: using MongoDB Atlas")


def use_memory() -> None:
    """Switch to the in-memory fallback store."""
    global USE_MEMORY_FALLBACK
    USE_MEMORY_FALLBACK = True
    log.warning("listing_store: using IN-MEMORY fallback (data will NOT persist)")


# ---------------------------------------------------------------------------
# geo
# ---------------------------------------------------------------------------
def haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km between two lat/lng points."""
    radius = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * radius * asin(sqrt(a))


# ---------------------------------------------------------------------------
# JSON serialization (Mongo _id -> listing_id, datetimes -> ISO)
# ---------------------------------------------------------------------------
def _jsonify(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _jsonify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonify(v) for v in value]
    return value


def serialize_listing(doc):
    """Return a clean JSON-able copy: _id -> listing_id, datetimes -> ISO strings."""
    if not doc:
        return None
    out = {}
    for key, value in doc.items():
        if key == "_id":
            out["listing_id"] = value
        else:
            out[key] = _jsonify(value)
    return out


def _set_nested(doc: dict, dotted_key: str, value) -> None:
    """Apply a dot-notation $set to an in-memory document (e.g. 'route.type')."""
    parts = dotted_key.split(".")
    cur = doc
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
def is_empty() -> bool:
    if USE_MEMORY_FALLBACK:
        return len(_mem_listings) == 0
    return _db.listings.count_documents({}) == 0


def create_listing(doc: dict) -> None:
    if USE_MEMORY_FALLBACK:
        _mem_listings[doc["_id"]] = doc
    else:
        _db.listings.replace_one({"_id": doc["_id"]}, doc, upsert=True)


def get_listing(listing_id: str):
    """Return the full serialized listing (listing_id instead of _id), or None."""
    if USE_MEMORY_FALLBACK:
        doc = _mem_listings.get(listing_id)
    else:
        doc = _db.listings.find_one({"_id": listing_id})
    return serialize_listing(doc)


def get_status(listing_id: str) -> dict:
    """Frontend polls this. 'processing' until the listing lands in the store."""
    doc = get_listing(listing_id)
    if doc is None:
        return {"listing_id": listing_id, "status": "processing"}
    return {"listing_id": listing_id, "status": doc["status"], "listing": doc}


def get_marketplace(lat: float, lng: float) -> list:
    """Resale listings only, distance computed per buyer coords, nearest-first."""
    if USE_MEMORY_FALLBACK:
        docs = [
            d for d in _mem_listings.values()
            if d.get("status") == "listed"
            and (d.get("route") or {}).get("type") in RESALE_TYPES
        ]
    else:
        docs = list(_db.listings.find(
            {"status": "listed", "route.type": {"$in": RESALE_TYPES}}
        ))

    items = []
    for doc in docs:
        item = serialize_listing(doc)
        loc = (doc.get("seller") or {}).get("location") or {}
        try:
            item["distance_km"] = round(haversine(lat, lng, loc["lat"], loc["lng"]), 2)
        except (KeyError, TypeError):
            item["distance_km"] = doc.get("distance_km")
        assets = doc.get("proof_assets") or []
        item["thumbnail"] = assets[0].get("image_url") if assets else None
        items.append(item)

    items.sort(key=lambda x: (x.get("distance_km") is None, x.get("distance_km") or 0))
    return items


def mark_sold(listing_id: str) -> None:
    if USE_MEMORY_FALLBACK:
        if listing_id in _mem_listings:
            _mem_listings[listing_id]["status"] = "sold"
    else:
        _db.listings.update_one({"_id": listing_id}, {"$set": {"status": "sold"}})


def update_listing(listing_id: str, fields: dict) -> None:
    """$set a flat dict of (possibly dot-notation) fields onto a listing."""
    if USE_MEMORY_FALLBACK:
        doc = _mem_listings.get(listing_id)
        if doc is not None:
            for key, value in fields.items():
                _set_nested(doc, key, value)
    else:
        _db.listings.update_one({"_id": listing_id}, {"$set": fields})


def create_order(order_doc: dict) -> None:
    if USE_MEMORY_FALLBACK:
        _mem_orders[order_doc["_id"]] = order_doc
    else:
        _db.orders.insert_one(order_doc)
