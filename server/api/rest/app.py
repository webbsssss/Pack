from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from server.api.rest.routes import health, enroll, verify, redteam, challenge, fido2
from server.storage.timescale.client import TimescaleClient
from server.storage.redis.client import RedisClient

logger = structlog.get_logger()

app = FastAPI(
    title="Behavioral Biometrics Engine",
    description="Keystroke + mouse dynamics auth API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    app.state.db = TimescaleClient()
    app.state.cache = RedisClient()
    await app.state.db.connect()
    await app.state.cache.connect()
    logger.info("api_startup", status="connected", db="timescale", cache="redis")

@app.on_event("shutdown")
async def shutdown():
    await app.state.db.close()
    await app.state.cache.close()
    logger.info("api_shutdown")

app.include_router(health.router, tags=["health"])
app.include_router(enroll.router, prefix="/v1", tags=["enrollment"])
app.include_router(verify.router, prefix="/v1", tags=["verification"])
app.include_router(redteam.router, prefix="/v1", tags=["redteam"])
app.include_router(challenge.router, prefix="/v1", tags=["challenge"])
app.include_router(fido2.router, prefix="/v1", tags=["fido2"])
