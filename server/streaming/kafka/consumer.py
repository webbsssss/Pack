import json
import structlog
from confluent_kafka import Consumer, KafkaException

logger = structlog.get_logger()

class BehavioralEventConsumer:
    def __init__(self, bootstrap_servers: str = "localhost:9092", group_id: str = "bb-engine"):
        self.consumer = Consumer({
            "bootstrap.servers": bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
        })
        
    def subscribe(self, topics: list[str]):
        self.consumer.subscribe(topics)
        logger.info("kafka_subscribed", topics=topics)
        
    def consume(self, callback, timeout: float = 1.0):
        msg = self.consumer.poll(timeout)
        if msg is None:
            return
        if msg.error():
            raise KafkaException(msg.error())
            
        event = json.loads(msg.value().decode())
        callback(event)
        
    def close(self):
        self.consumer.close()
