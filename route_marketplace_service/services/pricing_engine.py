"""Distance-aware pricing.

base_price is FIXED at the resale value the route engine computed; only delivery
varies with distance. Auditable, deterministic.
"""

AMAZON_FEE_RATE = 0.075


def quote(resale_value: float, distance_km: float) -> dict:
    """Return {base_price, delivery_fee, amazon_fee, seller_payout, buyer_total}."""
    base_price = resale_value
    delivery_fee = min(200, round(20 + 4.5 * distance_km))
    amazon_fee = round(AMAZON_FEE_RATE * base_price)
    seller_payout = base_price - amazon_fee
    buyer_total = base_price + delivery_fee
    return {
        "base_price": base_price,
        "delivery_fee": delivery_fee,
        "amazon_fee": amazon_fee,
        "seller_payout": seller_payout,
        "buyer_total": buyer_total,
    }
