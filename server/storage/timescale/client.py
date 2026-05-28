import os
import asyncpg
from typing import Any, List, Optional
import structlog

logger = structlog.get_logger()

class TimescaleClient:
    def __init__(self, dsn: str = None):
        self.dsn = dsn or os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/biometrics")
        self.pool: Optional[asyncpg.Pool] = None
        
    async def connect(self):
        self.pool = await asyncpg.create_pool(self.dsn, min_size=5, max_size=20)
        logger.info("timescale_connected")
        
    async def close(self):
        if self.pool:
            await self.pool.close()
            logger.info("timescale_closed")
            
    async def execute(self, query: str, *args) -> str:
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args)
            
    async def fetch(self, query: str, *args) -> List[asyncpg.Record]:
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, *args)
            
    async def fetchrow(self, query: str, *args) -> Optional[asyncpg.Record]:
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, *args)
            
    async def fetchval(self, query: str, *args) -> Any:
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, *args)
