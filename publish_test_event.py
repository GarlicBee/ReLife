"""End-to-end CloudAMQP check for the Route/Marketplace consumer.

Usage:
    python publish_test_event.py            # publish 1 test event + report queue depth
    python publish_test_event.py --peek     # only report queue depth, publish nothing

It uses the SAME connection settings as the app (config.CLOUDAMQP_URL), publishes a
HEALTH_CARD_CREATED event to the topic exchange with routing key health_card.created,
then passively reports how many messages are sitting unconsumed in the queue.

  - App NOT running  -> queue depth grows by 1 each publish (messages waiting).
  - App IS running   -> depth stays ~0 (consumer grabs + ACKs them immediately).
"""
import json
import sys

import pika

from route_marketplace_service import config

TEST_EVENT = {
    "event_type": "HEALTH_CARD_CREATED",
    "seller": {"seller_id": "client_qtest", "name": "Queue Test",
               "location": {"area": "Indiranagar", "lat": 12.9719, "lng": 77.6412}},
    "product": {"listing_id": "rl_queue_test_001", "name": "Adidas Ultraboost",
                "category": "shoes", "original_price": 5999},
    "health_card": {"quality_score": 81, "grade": "B", "usable": True, "repairable": True},
    "proof_assets": [{"step_id": "front_top_view",
                      "image_url": "http://localhost:8001/static/proofs/rl_queue_test_001/front.jpg",
                      "verified": True}],
}


def _params():
    if config.CLOUDAMQP_URL:
        return pika.URLParameters(config.CLOUDAMQP_URL)
    creds = pika.PlainCredentials(config.RABBITMQ_USER, config.RABBITMQ_PASS)
    return pika.ConnectionParameters(
        host=config.RABBITMQ_HOST, port=config.RABBITMQ_PORT,
        virtual_host=config.RABBITMQ_VHOST, credentials=creds,
    )


def main():
    peek_only = "--peek" in sys.argv
    conn = pika.BlockingConnection(_params())
    ch = conn.channel()

    # Make sure topology exists (idempotent — matches the consumer's declarations).
    ch.exchange_declare(exchange=config.RABBITMQ_EXCHANGE, exchange_type="topic", durable=True)
    ch.queue_declare(queue=config.RABBITMQ_QUEUE, durable=True)
    ch.queue_bind(exchange=config.RABBITMQ_EXCHANGE, queue=config.RABBITMQ_QUEUE,
                  routing_key=config.RABBITMQ_BINDING_KEY)

    if not peek_only:
        ch.basic_publish(
            exchange=config.RABBITMQ_EXCHANGE,
            routing_key=config.RABBITMQ_BINDING_KEY,
            body=json.dumps(TEST_EVENT),
            properties=pika.BasicProperties(delivery_mode=2),  # persistent
        )
        print(f"published 1 event (listing_id={TEST_EVENT['product']['listing_id']}) "
              f"-> exchange '{config.RABBITMQ_EXCHANGE}' key '{config.RABBITMQ_BINDING_KEY}'")

    # Passive declare returns the live message count without consuming.
    res = ch.queue_declare(queue=config.RABBITMQ_QUEUE, durable=True, passive=True)
    print(f"queue '{config.RABBITMQ_QUEUE}' now has {res.method.message_count} message(s) waiting, "
          f"{res.method.consumer_count} consumer(s) attached")

    conn.close()


if __name__ == "__main__":
    main()
