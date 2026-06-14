"""MongoDB Atlas connection (sync pymongo).

The consumer runs in a background thread, so the synchronous pymongo driver is
the simplest, safest choice here. TLS uses certifi's CA bundle because Atlas +
pymongo commonly fails with SSL CERTIFICATE_VERIFY_FAILED otherwise (esp. macOS).
"""
import logging

import certifi
from pymongo import MongoClient

from . import config

log = logging.getLogger("relife.db")

_client = None
_db = None


def connect():
    """Connect to Atlas and ping. Returns the db handle on success, else None.

    Never raises — callers fall back to an in-memory store so the demo survives a
    flaky network or missing URI.
    """
    global _client, _db

    if not config.MONGODB_URI:
        log.warning("MONGODB_URI is not set - skipping Atlas connection.")
        return None

    try:
        _client = MongoClient(
            config.MONGODB_URI,
            tlsCAFile=certifi.where(),       # reliable TLS on all machines
            serverSelectionTimeoutMS=8000,   # fail fast with a clear error
        )
        _client.admin.command("ping")
        _db = _client[config.MONGO_DB]
        log.info("Connected to MongoDB Atlas (db=%s)", config.MONGO_DB)
        return _db
    except Exception as exc:  # noqa: BLE001 - intentional broad catch for resilience
        log.error("MongoDB Atlas connection FAILED: %s", exc)
        log.error("Falling back to in-memory store (data will not persist).")
        return None


def get_db():
    """Return the connected database handle (or None if not connected)."""
    return _db
