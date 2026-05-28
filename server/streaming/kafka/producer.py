import json
import structlog
from confluent_kafka import Producer

logger = structlog.get_logger()

class BehavioralEventProducer:
    def __init__(self, bootstrap_servers: str = "localhost:9092"):
        self.producer = Producer({
            "bootstrap.servers": bootstrap_servers,
            "compression.type": "zstd",
            "batch.size": 65536,
            "linger.ms": 10,
        })
        
    def produce(self, topic: str, event: dict):
        key = event.get("user_pseudonym", "unknown")
        value = json.dumps(event)
        self.producer.produce(
            topic,
            key=key.encode(),
            value=value.encode(),
            callback=self._delivery_report
        )
        self.producer.poll(0)
        
    def flush(self):
        self.producer.flush()
        
    def _delivery_report(self, err, msg):
        if err:
            logger.error("kafka_produce_error", error=str(err))
        else:
            logger.debug("kafka_produced", topic=msg.topic(), partition=msg.partition())
