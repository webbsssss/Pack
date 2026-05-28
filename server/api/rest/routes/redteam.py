from fastapi import APIRouter, Request
from pydantic import BaseModel
import structlog
import asyncio

from server.redteam.evaluation.benchmark import RedTeamBenchmark

router = APIRouter()
logger = structlog.get_logger()

class RedTeamRequest(BaseModel):
    target_user: str = "demo_user"
    attack_types: list[str] | None = None  # None = run all

class RedTeamResponse(BaseModel):
    total_attacks: int
    blocked_by_api: int
    detected_by_offline: int
    block_rate: float
    detection_rate: float
    results: list[dict]

@router.post("/redteam/evaluate", response_model=RedTeamResponse)
async def redteam_evaluate(request: Request, body: RedTeamRequest):
    benchmark = RedTeamBenchmark()
    
    if body.attack_types:
        results = []
        for attack in body.attack_types:
            result = await benchmark.run_attack(attack, body.target_user)
            results.append(result)
            
        blocked = sum(1 for r in results if r.get("blocked"))
        detected = sum(1 for r in results if r.get("detection_rate", 0) > 0.5)
        
        return RedTeamResponse(
            total_attacks=len(body.attack_types),
            blocked_by_api=blocked,
            detected_by_offline=detected,
            block_rate=blocked / max(1, len(body.attack_types)),
            detection_rate=detected / max(1, len(body.attack_types)),
            results=results
        )
    else:
        report = await benchmark.run_full_suite(body.target_user)
        return RedTeamResponse(**report)
