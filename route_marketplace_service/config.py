"""Environment configuration. Loaded from a local .env (never commit real creds)."""
import os

from dotenv import load_dotenv

# Loads variables from a .env file in the current working directory (or parents).
load_dotenv()

# --- RabbitMQ ---
# If CLOUDAMQP_URL (or RABBITMQ_URL) is set, it wins: it carries host, port, vhost,
# credentials and TLS in one amqps:// string. Otherwise we fall back to the discrete
# fields below (local broker default).
CLOUDAMQP_URL = os.getenv("CLOUDAMQP_URL", "") or os.getenv("RABBITMQ_URL", "")
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_VHOST = os.getenv("RABBITMQ_VHOST", "/")
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "relife")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "relife123")
RABBITMQ_EXCHANGE = os.getenv("RABBITMQ_EXCHANGE", "relife.events")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "route_marketplace_queue")
RABBITMQ_BINDING_KEY = os.getenv("RABBITMQ_BINDING_KEY", "health_card.created")

# --- MongoDB Atlas ---
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGO_DB = os.getenv("MONGO_DB", "relife")
