"""Match window + warehouse fallback.

Resale routes get a buyer-matching window; when it elapses with no buyer the item
escalates to a fallback route (warehouse resale / donate / recycle).
"""
from datetime import datetime, timedelta, timezone

# Route type -> hours buyers have to claim before escalation.
WINDOWS = {
    "Premium ReLife Resale": 72,
    "Value ReLife Resale": 48,
}


def assign(route_type: str) -> dict:
    """Return {window_hours, deadline, fallback}. Non-resale routes get all None."""
    hours = WINDOWS.get(route_type)
    if hours is None:
        return {"window_hours": None, "deadline": None, "fallback": None}

    deadline = datetime.now(timezone.utc) + timedelta(hours=hours)
    return {
        "window_hours": hours,
        "deadline": deadline,
        "fallback": f"Amazon warehouse pickup if no buyer found within {hours}h.",
    }


def expire(listing: dict) -> dict:
    """Re-evaluate a listing whose window elapsed. Return {type, why}.

        resale_value > 300 -> Amazon Warehouse Resale
        elif usable        -> Donate
        else               -> Recycle
    """
    resale_value = (listing.get("route") or {}).get("resale_value", 0) or 0
    usable = (listing.get("health_card") or {}).get("usable", False)

    if resale_value > 300:
        return {
            "type": "Amazon Warehouse Resale",
            "why": (
                f"Match window elapsed; resale value Rs.{resale_value} > Rs.300 "
                f"-> Amazon Warehouse Resale."
            ),
        }
    if usable:
        return {
            "type": "Donate",
            "why": "Match window elapsed; still usable but low value -> Donate.",
        }
    return {
        "type": "Recycle",
        "why": "Match window elapsed; not usable -> Recycle.",
    }
