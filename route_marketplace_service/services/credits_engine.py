"""Green credits.

CO2 saved is higher for short hauls; route bonus rewards greener outcomes
(Donate > resale > refurbish > recycle). Deterministic.
"""

ROUTE_BONUS = {
    "Donate": 200,
    "Premium ReLife Resale": 50,
    "Value ReLife Resale": 40,
    "Refurbish": 20,
    "Recycle": 10,
}


def calc(route_type: str, distance_km: float) -> dict:
    """Return {seller, buyer, co2_saved_kg}."""
    co2_saved_kg = 4.0 + (1.0 if distance_km < 5 else 0)
    route_bonus = ROUTE_BONUS.get(route_type, 0)
    seller = route_bonus + round(co2_saved_kg * 5)
    buyer = 30 + round(co2_saved_kg * 2.5)
    return {"seller": seller, "buyer": buyer, "co2_saved_kg": co2_saved_kg}
