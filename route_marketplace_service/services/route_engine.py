"""Deterministic route engine.

CRITICAL: this is pure-Python rules, NOT an LLM. Every decision is auditable and
unit-tested. Given a health card + product, it decides where an item should go.
"""

# Grade -> fraction of original price recoverable as resale value.
GRADE_FACTOR = {"A": 0.45, "B": 0.30, "C": 0.18, "D": 0.10}

AMAZON_FEE_RATE = 0.075  # 7.5% marketplace fee


def decide(health_card: dict, product: dict) -> dict:
    """Return {type, resale_value, donate_available, why}.

    Stage 1 (condition):
        not usable & not repairable -> Recycle
        not usable & repairable     -> Refurbish
        usable                      -> Stage 2
    Stage 2 (resale economics, only when usable):
        resale_value = round(original_price * grade_factor)
        net_payout   = resale_value - 7.5% Amazon fee
        q>=80 & net_payout>150 -> Premium ReLife Resale
        q>=50 & net_payout>0   -> Value ReLife Resale
        otherwise (still usable) -> Donate
    """
    usable = bool(health_card.get("usable"))
    repairable = bool(health_card.get("repairable"))
    q = health_card.get("quality_score", 0) or 0
    grade = (health_card.get("grade") or "D").upper()
    original_price = product.get("original_price", 0) or 0

    # --- Stage 1: condition gate ---
    if not usable and not repairable:
        return {
            "type": "Recycle",
            "resale_value": 0,
            "donate_available": False,
            "why": "Not usable and not repairable -> Recycle.",
        }
    if not usable and repairable:
        return {
            "type": "Refurbish",
            "resale_value": 0,
            "donate_available": False,
            "why": "Not usable but repairable -> Refurbish for repair before relisting.",
        }

    # --- Stage 2: resale economics (item is usable) ---
    factor = GRADE_FACTOR.get(grade, 0.10)
    resale_value = round(original_price * factor)
    amazon_fee = round(AMAZON_FEE_RATE * resale_value)
    net_payout = resale_value - amazon_fee

    if q >= 80 and net_payout > 150:
        return {
            "type": "Premium ReLife Resale",
            "resale_value": resale_value,
            "donate_available": True,
            "why": (
                f"Usable, grade {grade}, quality {q} >= 80, "
                f"net payout Rs.{net_payout} > Rs.150 -> Premium ReLife Resale."
            ),
        }
    if q >= 50 and net_payout > 0:
        return {
            "type": "Value ReLife Resale",
            "resale_value": resale_value,
            "donate_available": True,
            "why": (
                f"Usable, grade {grade}, quality {q} >= 50, "
                f"net payout Rs.{net_payout} > Rs.0 -> Value ReLife Resale."
            ),
        }
    return {
        "type": "Donate",
        "resale_value": resale_value,
        "donate_available": True,
        "why": (
            f"Usable but resale not viable (quality {q}, "
            f"net payout Rs.{net_payout}) -> Donate."
        ),
    }
