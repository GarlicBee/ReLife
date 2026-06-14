"""Pure-engine tests — NO Atlas, NO RabbitMQ. These are a credibility asset:
they prove the routing is deterministic and auditable.
"""
from route_marketplace_service.services.match_window import assign
from route_marketplace_service.services.route_engine import decide


def hc(usable, repairable, quality_score, grade):
    return {
        "usable": usable,
        "repairable": repairable,
        "quality_score": quality_score,
        "grade": grade,
    }


def prod(original_price):
    return {"listing_id": "t", "original_price": original_price}


# --- route engine ---
def test_like_new_high_score_is_premium():
    r = decide(hc(True, True, 92, "A"), prod(72000))
    assert r["type"] == "Premium ReLife Resale"
    assert r["resale_value"] == round(72000 * 0.45)
    assert r["donate_available"] is True


def test_medium_is_value():
    r = decide(hc(True, True, 64, "B"), prod(12000))
    assert r["type"] == "Value ReLife Resale"


def test_usable_but_worthless_is_donate():
    r = decide(hc(True, False, 45, "D"), prod(900))
    assert r["type"] == "Donate"
    assert r["donate_available"] is True


def test_not_usable_but_repairable_is_refurbish():
    r = decide(hc(False, True, 20, "C"), prod(45000))
    assert r["type"] == "Refurbish"
    assert r["donate_available"] is False


def test_not_usable_not_repairable_is_recycle():
    r = decide(hc(False, False, 10, "D"), prod(1000))
    assert r["type"] == "Recycle"
    assert r["donate_available"] is False


# --- match window ---
def test_window_premium_is_72h():
    assert assign("Premium ReLife Resale")["window_hours"] == 72


def test_window_value_is_48h():
    assert assign("Value ReLife Resale")["window_hours"] == 48


def test_window_other_is_none():
    assert assign("Donate")["window_hours"] is None
    assert assign("Recycle")["window_hours"] is None
