"""FastAPI app (port 8002).

On startup: connect to Atlas (fall back to in-memory if unreachable), ensure
indexes, seed the marketplace if empty, and start the RabbitMQ consumer in a
background thread so the HTTP API stays responsive.
"""
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .consumer import event_handler, rabbit_consumer
from .data import dummy
from .routers import buy, debug, marketplace
from .services import listing_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("relife.main")


def _seed_if_empty():
    if not listing_store.is_empty():
        log.info("Listings already present; skipping seed.")
        return
    log.info("Seeding marketplace with %d demo listings...", len(dummy.SEED_EVENTS))
    for ev in dummy.SEED_EVENTS:
        try:
            event_handler.process_event(ev)
        except Exception as exc:  # noqa: BLE001
            log.error("seed failed for %s: %s", ev.get("product", {}).get("listing_id"), exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1) Connect to Atlas (or fall back to in-memory).
    handle = db.connect()
    if handle is not None:
        listing_store.use_mongo(handle)
    else:
        listing_store.use_memory()

    # 2) Seed if empty.
    _seed_if_empty()

    # 3) Start the RabbitMQ consumer in a daemon thread.
    threading.Thread(
        target=rabbit_consumer.start_consumer,
        name="rabbit-consumer",
        daemon=True,
    ).start()

    yield
    log.info("Shutting down.")


app = FastAPI(
    title="ReLife Route/Marketplace Service",
    version="1.0.0",
    description="Consumes HEALTH_CARD_CREATED events, routes them deterministically, "
                "and serves the marketplace + buy APIs.",
    lifespan=lifespan,
)

# CORS open (hackathon demo).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)

app.include_router(marketplace.router)
app.include_router(buy.router)
app.include_router(debug.router)


@app.get("/", tags=["meta"])
def root():
    return {
        "service": "route_marketplace_service",
        "status": "ok",
        "store": "memory" if listing_store.USE_MEMORY_FALLBACK else "atlas",
    }


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
