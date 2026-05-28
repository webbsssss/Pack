from fastapi import APIRouter, Request
from pydantic import BaseModel
import structlog

from server.risk.challenge_engine import ChallengeEngine, AdaptivePolicyEngine

router = APIRouter()
logger = structlog.get_logger()

challenge_engine = ChallengeEngine()
policy_engine = AdaptivePolicyEngine()

class IssueChallengeRequest(BaseModel):
    user_pseudonym: str
    session_id: str
    challenge_type: str | None = None

class IssueChallengeResponse(BaseModel):
    challenge_id: str
    challenge_type: str
    data: dict
    expires_at: float

class ValidateChallengeRequest(BaseModel):
    challenge_id: str
    response: str

class ValidateChallengeResponse(BaseModel):
    is_valid: bool
    confidence: float
    next_action: str  # PASS, BLOCK, RETRY

@router.post("/challenge/issue", response_model=IssueChallengeResponse)
async def issue_challenge(request: Request, body: IssueChallengeRequest):
    challenge = challenge_engine.issue_challenge(body.challenge_type)
    
    logger.info("challenge_issued", user=body.user_pseudonym, type=challenge.challenge_type)
    
    return IssueChallengeResponse(
        challenge_id=challenge.challenge_id,
        challenge_type=challenge.challenge_type,
        data=challenge.data,
        expires_at=challenge.expires_at
    )

@router.post("/challenge/validate", response_model=ValidateChallengeResponse)
async def validate_challenge(request: Request, body: ValidateChallengeRequest):
    is_valid, confidence = challenge_engine.validate_challenge(body.challenge_id, body.response)
    
    # Bot detection: if reaction time < 100ms, auto-fail
    if body.response.isdigit():
        reaction_ms = int(body.response)
        if reaction_ms < 100:
            is_valid = False
            confidence = 0.0
            logger.warning("bot_reaction_time_detected", ms=reaction_ms)
    
    next_action = "PASS" if is_valid else "BLOCK"
    if not is_valid and confidence == 0:
        next_action = "RETRY"
    
    logger.info("challenge_validated", valid=is_valid, confidence=confidence, next_action=next_action)
    
    return ValidateChallengeResponse(
        is_valid=is_valid,
        confidence=confidence,
        next_action=next_action
    )

@router.post("/policy/decide")
async def policy_decide(request: Request, context: dict):
    action = policy_engine.decide(context)
    return {"action": action, "context": context}
