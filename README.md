# ReLife — Route / Marketplace Service

Backend business-logic service for the **ReLife** hackathon app. It **consumes
`HEALTH_CARD_CREATED` events from RabbitMQ**, turns them into marketplace
listings using a **deterministic pure-Python route engine** (no LLM), persists
everything in **MongoDB Atlas**, and serves the **marketplace + buy APIs**.

> **Routing is deterministic, auditable, and unit-tested.** No model calls, no
> randomness — the same input always produces the same route.

---

## What it owns

- RabbitMQ consumer (background thread; HTTP API stays responsive)
- Deterministic route engine (Recycle / Refurbish / Donate / Value / Premium)
- Distance-aware pricing (fixed base price, variable delivery)
- Green credits (CO₂ + route bonus)
- Match window + warehouse fallback escalation
- MongoDB Atlas persistence (`listings`, `orders`) with in-memory fallback
- Marketplace + buy REST APIs

---

## Architecture

```
RabbitMQ (relife.events / health_card.created)
        │  HEALTH_CARD_CREATED
        ▼
  rabbit_consumer ──► event_handler ──► route_engine ─┐
                                        pricing_engine │── full listing doc
                                        credits_engine │
                                        match_window  ─┘
                                              │
                                              ▼
                                   listing_store (MongoDB Atlas)
                                              │
                  ┌───────────────────────────┼───────────────────────────┐
              GET /marketplace          GET /listing/{id}             POST /buy
```

---

## 1. MongoDB Atlas setup (cloud, not local)

1. Create a free cluster at <https://cloud.mongodb.com> (e.g. `Cluster0`).
2. **Database Access** → add a database user (username + password).
3. **Network Access** → add your IP, or `0.0.0.0/0` for the demo (allow from anywhere).
4. **Connect → Drivers → Python** → copy the `mongodb+srv://...` connection string.
5. Copy `.env.example` to `.env` and paste the SRV URI into `MONGODB_URI`
   (fill in your user/password). Keep `MONGO_DB=relife`.

> TLS is handled via `certifi` (`tlsCAFile=certifi.where()`), which avoids the
> common `SSL: CERTIFICATE_VERIFY_FAILED` error with Atlas + pymongo.
> Connection uses `serverSelectionTimeoutMS=8000` so a bad network fails fast.

Indexes (`listings.status`, `orders.listing_id`) are created automatically on
startup. Listings use `_id = listing_id` so you can find them directly in the
Atlas **Collections** UI.

---

## 2. RabbitMQ (local via Docker)

```bash
docker run -d --name relife-rabbit -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=relife -e RABBITMQ_DEFAULT_PASS=relife123 \
  rabbitmq:3-management
```

Management UI: <http://localhost:15672> (login `relife` / `relife123`).
The service declares the exchange/queue/binding on startup, so they appear in
the UI automatically once the API is running.

---

## 3. Install & run

```bash
pip install -r requirements.txt
cp .env.example .env          # then edit .env with your real Atlas URI
uvicorn route_marketplace_service.main:app --reload --port 8002
```

On startup you should see logs for the Atlas ping, seeding (4 listings), and the
RabbitMQ consumer binding. Open <http://localhost:8002/docs> for Swagger UI.

**Resilience:** if Atlas or RabbitMQ are unreachable, the API does **not** crash.
Atlas-down → in-memory fallback store (same signatures). RabbitMQ-down → retries
a few times, then runs API-only. Seed listings always serve.

---

## 4. Run the tests

```bash
pytest
```

Tests cover the pure engine functions (route decisions + match windows) and do
**not** require Atlas or RabbitMQ.

---

## 5. Test the pipeline WITHOUT RabbitMQ

A RabbitMQ delivery is just `json.loads(body)` → `process_event(...)`. The
`POST /debug/ingest` endpoint runs that exact same pipeline, so you can feed it a
raw `HEALTH_CARD_CREATED` event file and watch it route + persist — no broker
needed. (The consumer thread still tries to connect on startup and fails
gracefully; those retry log lines are expected.)

```bash
# real curl (curl.exe on Windows) — send the file body verbatim
curl.exe -X POST http://localhost:8002/debug/ingest \
  -H "Content-Type: application/json" \
  --data-binary "@D:\HackOn\health_card_created.sample.json"

# then see it in the marketplace / gallery
curl.exe "http://localhost:8002/marketplace?lat=12.9460&lng=77.6250"
curl.exe "http://localhost:8002/listing/rl_shoe_a1b2c3d4"
```

PowerShell native equivalent:

```powershell
Invoke-RestMethod -Uri http://localhost:8002/debug/ingest -Method Post `
  -ContentType "application/json" -InFile "D:\HackOn\health_card_created.sample.json"
```

Or open <http://localhost:8002/docs>, expand **POST /debug/ingest → Try it out**,
paste the event JSON, and **Execute**.

---

## Route logic (deterministic)

**Stage 1 — condition**

| usable | repairable | route       |
|:------:|:----------:|-------------|
| no     | no         | **Recycle** |
| no     | yes        | **Refurbish** |
| yes    | —          | → Stage 2   |

**Stage 2 — resale economics (item is usable)**

`resale_value = round(original_price × grade_factor)` where
`A=0.45, B=0.30, C=0.18, D=0.10`.
`amazon_fee = round(0.075 × resale_value)`, `net_payout = resale_value − amazon_fee`.

| condition                          | route                     |
|------------------------------------|---------------------------|
| `q ≥ 80` and `net_payout > 150`    | **Premium ReLife Resale** |
| `q ≥ 50` and `net_payout > 0`      | **Value ReLife Resale**   |
| otherwise (still usable)           | **Donate**                |

**Match window:** Premium → 72h, Value → 48h, others → none.
**Expire escalation:** `resale_value > 300` → Amazon Warehouse Resale;
elif usable → Donate; else → Recycle.

**Pricing:** base price fixed at `resale_value`;
`delivery_fee = min(200, round(20 + 4.5 × distance_km))`;
`seller_payout = base − amazon_fee`; `buyer_total = base + delivery_fee`.

**Credits:** `co2_saved_kg = 4.0 + (1.0 if distance_km < 5 else 0)`;
route bonus Donate=200 / Premium=50 / Value=40 / Refurbish=20 / Recycle=10;
`seller = bonus + round(co2×5)`, `buyer = 30 + round(co2×2.5)`.

---

## API reference

| Method | Path                          | Purpose                                  |
|--------|-------------------------------|------------------------------------------|
| GET    | `/marketplace?lat=&lng=`      | Resale listings, nearest-first, thumbnails |
| GET    | `/listing/{id}`               | Full listing incl. all proof assets (gallery) |
| GET    | `/listing/status/{id}`        | Poll: `processing` → `listed`/etc.       |
| POST   | `/buy`                        | Mark sold + create order                 |
| POST   | `/listing/{id}/expire`        | Demo: force match-window escalation      |

### curl examples

```bash
# Marketplace near buyer_1 (~Koramangala)
curl "http://localhost:8002/marketplace?lat=12.9460&lng=77.6250"

# Full listing (buyer gallery, all 7 proof assets)
curl "http://localhost:8002/listing/seed_iphone12"

# Poll status
curl "http://localhost:8002/listing/status/seed_iphone12"

# Buy
curl -X POST "http://localhost:8002/buy" \
  -H "Content-Type: application/json" \
  -d '{"listing_id":"seed_iphone12","buyer_id":"buyer_1"}'

# Demo warehouse escalation
curl -X POST "http://localhost:8002/listing/seed_iphone12/expire"
```

---

## Publish a test event from the RabbitMQ UI

1. Open <http://localhost:15672> → **Exchanges** → `relife.events`
   (created by the service on startup).
2. Scroll to **Publish message**.
3. **Routing key:** `health_card.created`
4. **Payload:** paste the JSON below, then **Publish message**.
5. Poll `GET /listing/status/lst_live_001` — it flips from `processing` to
   `listed`, and the item appears in `GET /marketplace`.

```json
{
  "event": "HEALTH_CARD_CREATED",
  "seller": { "id": "client_1", "name": "Client 1",
              "location": { "lat": 12.9352, "lng": 77.6245 } },
  "product": { "listing_id": "lst_live_001", "name": "Apple iPad Air",
               "category": "electronics", "original_price": 55000 },
  "health_card": { "usable": true, "repairable": true,
                   "quality_score": 88, "grade": "A" },
  "proof_assets": [
    { "type": "front",        "image_url": "mock://relife/proofs/ipad/front.jpg" },
    { "type": "back",         "image_url": "mock://relife/proofs/ipad/back.jpg" },
    { "type": "left_side",    "image_url": "mock://relife/proofs/ipad/left.jpg" },
    { "type": "right_side",   "image_url": "mock://relife/proofs/ipad/right.jpg" },
    { "type": "top",          "image_url": "mock://relife/proofs/ipad/top.jpg" },
    { "type": "serial_label", "image_url": "mock://relife/proofs/ipad/serial.jpg" },
    { "type": "accessories",  "image_url": "mock://relife/proofs/ipad/box.jpg" }
  ]
}
```

> All 7 proof assets are persisted verbatim and returned by `GET /listing/{id}`.

---

## Seed data

On first startup (empty `listings`), four demo listings are seeded spanning every
route: **Premium** (`seed_iphone12`), **Value** (`seed_headphones`),
**Donate** (`seed_plushtoy`), **Refurbish** (`seed_laptop`). Only the resale
ones are buyer-visible; the rest persist with their route status but stay off the
marketplace.

---

## Production note

> In the prototype, RabbitMQ runs locally through Docker and MongoDB is hosted on
> MongoDB Atlas. In production, the broker maps naturally to Amazon SQS / SNS /
> EventBridge for scalable async routing, and Atlas can run as a managed cluster
> or map to DynamoDB / DocumentDB.

---

## Not in scope

No LLM calls, no event producer (consume-only), no auth, no real
payments/escrow, no real geocoding, no local/dockerized Mongo (Atlas only), no S3.
