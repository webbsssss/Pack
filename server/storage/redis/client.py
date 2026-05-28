import os
import redis.asyncio as redis
from typing import Optional
import structlog

logger = structlog.get_logger()

class RedisClient:
    def __init__(self, url: str = None):
        self.url = url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.client: Optional[redis.Redis] = None
        
    async def connect(self):
        self.client = redis.from_url(self.url, decode_responses=True)
        await self.client.ping()
        logger.info("redis_connected")
        
    async def close(self):
        if self.client:
            await self.client.close()
            logger.info("redis_closed")
            
    async def get(self, key: str) -> Optional[str]:
        return await self.client.get(key)
        
    async def set(self, key: str, value: str, ttl: int = 3600):
        await self.client.setex(key, ttl, value)
        
    async def delete(self, key: str):
        await self.client.delete(key)
