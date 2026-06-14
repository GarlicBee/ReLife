"""Demo data: buyers, seed events, and constants.

Seed events are raw HEALTH_CARD_CREATED payloads. On startup they are run through
the SAME engine pipeline as live events, so the marketplace + gallery work before
any real event arrives. They span all four routes (Premium / Value / Donate /
Refurbish).
"""

# Koramangala seller (the spec anchor point).
KORAMANGALA = {"lat": 12.9352, "lng": 77.6245}

# Three demo buyers with lat/lng. buyer_1 is ~1.2 km from the Koramangala seller.
BUYERS = [
    {"id": "buyer_1", "name": "Asha",  "location": {"lat": 12.9460, "lng": 77.6250}},  # ~1.2 km
    {"id": "buyer_2", "name": "Ravi",  "location": {"lat": 12.9719, "lng": 77.6412}},  # ~4-5 km
    {"id": "buyer_3", "name": "Meera", "location": {"lat": 12.9100, "lng": 77.6000}},  # ~4 km
]

# Buyer used to compute distance for live events that omit distance_km.
DEMO_BUYER_LOCATION = BUYERS[0]["location"]


def make_proof_assets(slug: str, name: str) -> list:
    """Build a 7-asset proof gallery (mock:// URLs are fine for the demo)."""
    views = ["front", "back", "left_side", "right_side", "top", "serial_label", "accessories"]
    return [
        {
            "type": view,
            "image_url": f"mock://relife/proofs/{slug}/{view}.jpg",
            "label": f"{name} - {view.replace('_', ' ')}",
        }
        for view in views
    ]


# Distinct seller locations so nearest-first sorting is visible in the marketplace.
_SELLER_KORAMANGALA = {"id": "client_1", "name": "Client 1", "location": KORAMANGALA}
_SELLER_INDIRANAGAR = {"id": "client_2", "name": "Client 2", "location": {"lat": 12.9719, "lng": 77.6412}}
_SELLER_HSR = {"id": "client_3", "name": "Client 3", "location": {"lat": 12.9116, "lng": 77.6389}}
_SELLER_JAYANAGAR = {"id": "client_4", "name": "Client 4", "location": {"lat": 12.9250, "lng": 77.5938}}


SEED_EVENTS = [
    # 1) Premium ReLife Resale: like-new, high score, grade A.
    {
        "event": "HEALTH_CARD_CREATED",
        "seller": _SELLER_KORAMANGALA,
        "product": {
            "listing_id": "seed_iphone12",
            "name": "Apple iPhone 12 (128GB)",
            "category": "electronics",
            "original_price": 72000,
        },
        "health_card": {"usable": True, "repairable": True, "quality_score": 92, "grade": "A"},
        "proof_assets": make_proof_assets("seed_iphone12", "iPhone 12"),
        "distance_km": 1.2,
    },
    # 2) Value ReLife Resale: good but mid-tier, grade B.
    {
        "event": "HEALTH_CARD_CREATED",
        "seller": _SELLER_INDIRANAGAR,
        "product": {
            "listing_id": "seed_headphones",
            "name": "Sony WH-1000XM3 Headphones",
            "category": "audio",
            "original_price": 12000,
        },
        "health_card": {"usable": True, "repairable": True, "quality_score": 64, "grade": "B"},
        "proof_assets": make_proof_assets("seed_headphones", "Sony Headphones"),
        "distance_km": 3.4,
    },
    # 3) Donate-case: usable but resale not viable (low score, low value).
    {
        "event": "HEALTH_CARD_CREATED",
        "seller": _SELLER_HSR,
        "product": {
            "listing_id": "seed_plushtoy",
            "name": "Plush Teddy Bear",
            "category": "toys",
            "original_price": 900,
        },
        "health_card": {"usable": True, "repairable": False, "quality_score": 45, "grade": "D"},
        "proof_assets": make_proof_assets("seed_plushtoy", "Teddy Bear"),
        "distance_km": 6.0,
    },
    # 4) Refurbish-case: not usable but repairable.
    {
        "event": "HEALTH_CARD_CREATED",
        "seller": _SELLER_JAYANAGAR,
        "product": {
            "listing_id": "seed_laptop",
            "name": "Dell Inspiron Laptop (faulty)",
            "category": "electronics",
            "original_price": 45000,
        },
        "health_card": {"usable": False, "repairable": True, "quality_score": 20, "grade": "C"},
        "proof_assets": make_proof_assets("seed_laptop", "Dell Laptop"),
        "distance_km": 2.5,
    },
]
