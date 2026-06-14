"""RabbitMQ consumer (pika, blocking) — runs in a background thread.

Declares the topic exchange + durable queue, binds health_card.created, and feeds
each message to event_handler.process_event. Errors are logged and ACKed (no
poison loop). If the broker is down at startup we retry a few times then give up
gracefully so the HTTP API + seed data keep serving.
"""
import json
import logging
import time

import pika

from .. import config
from . import event_handler

log = logging.getLogger("relife.consumer")


def _on_message(ch, method, properties, body):
    try:
        event = json.loads(body)
        event_handler.process_event(event)
    except Exception as exc:  # noqa: BLE001 - never let one bad message kill the consumer
        log.error("event processing failed (ACKing to avoid poison loop): %s", exc)
    finally:
        ch.basic_ack(delivery_tag=method.delivery_tag)


def _build_params() -> pika.ConnectionParameters:
    """Prefer a full CloudAMQP/RabbitMQ URL (handles host, port, vhost, creds, TLS);
    otherwise build params from the discrete fields (local broker)."""
    if config.CLOUDAMQP_URL:
        params = pika.URLParameters(config.CLOUDAMQP_URL)
        # URLParameters doesn't carry these unless present in the query string.
        params.heartbeat = 30
        params.blocked_connection_timeout = 30
        return params

    creds = pika.PlainCredentials(config.RABBITMQ_USER, config.RABBITMQ_PASS)
    return pika.ConnectionParameters(
        host=config.RABBITMQ_HOST,
        port=config.RABBITMQ_PORT,
        virtual_host=config.RABBITMQ_VHOST,
        credentials=creds,
        heartbeat=30,
        blocked_connection_timeout=30,
    )


def start_consumer(max_retries: int = 5, retry_delay: int = 3) -> None:
    """Connect (with retries) and consume forever. Returns if the broker is down."""
    params = _build_params()

    conn = None
    for attempt in range(1, max_retries + 1):
        try:
            conn = pika.BlockingConnection(params)
            break
        except Exception as exc:  # noqa: BLE001
            log.warning("RabbitMQ connect attempt %d/%d failed: %s", attempt, max_retries, exc)
            time.sleep(retry_delay)

    if conn is None:
        log.error(
            "RabbitMQ unreachable after %d attempts; consumer disabled. "
            "HTTP API + seed listings still serve.",
            max_retries,
        )
        return

    try:
        ch = conn.channel()
        ch.exchange_declare(
            exchange=config.RABBITMQ_EXCHANGE, exchange_type="topic", durable=True
        )
        ch.queue_declare(queue=config.RABBITMQ_QUEUE, durable=True)
        ch.queue_bind(
            exchange=config.RABBITMQ_EXCHANGE,
            queue=config.RABBITMQ_QUEUE,
            routing_key=config.RABBITMQ_BINDING_KEY,
        )
        ch.basic_qos(prefetch_count=1)
        ch.basic_consume(queue=config.RABBITMQ_QUEUE, on_message_callback=_on_message)
        log.info(
            "RabbitMQ consumer listening on queue '%s' (key '%s', exchange '%s')",
            config.RABBITMQ_QUEUE, config.RABBITMQ_BINDING_KEY, config.RABBITMQ_EXCHANGE,
        )
        ch.start_consuming()
    except Exception as exc:  # noqa: BLE001
        log.error("consumer loop error: %s", exc)
