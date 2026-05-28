from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from typing import List
import uuid
import os
import structlog
import json
import numpy as np

from server.models.keystroke.model_manager import KeystrokeModelManager
from server.models.fusion.moe_fusion import SimpleFusion
from server.models.calibration.conformal_predictor import ConformalPredictor
from server.security.zk_prover import ZKBehavioralProof

router = APIRouter()
logger = structlog.get_logger()

class KeystrokeEvent(BaseModel):
    key: str
    code: str
    keydown_ms: float
    keyup_ms: float

class MouseEvent(BaseModel):
    x: float
    y: float
    timestamp: float
    type: str = "move"
    v_mag: float | None = None
    a_mag: float | None = None
    curvature: float | None = None
    straightness_index: float | None = None
    angular_velocity: float | None = None
    jerk_mag: float | None = None

class VerifyRequest(BaseModel):
    user_pseudonym: str = Field(..., min_length=3, max_length=64)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = "default"
    events: List[KeystrokeEvent] = Field(default_factory=list)
    mouse_events: List[MouseEvent] = Field(default_factory=list)

class RiskBreakdown(BaseModel):
    keystroke: float
    mouse: float = 0.0
    touch: float = 0.0

class VerifyResponse(BaseModel):
    session_id: str
    user_pseudonym: str
    risk_score: float
    risk_level: str
    decision: str
    breakdown: RiskBreakdown
    model_version: str = "isolation_forest_v1"
    p_value: float = 0.0
    conformal_guarantee: str = ""
    zk_verified: bool = False
    challenge_recommended: bool = False
    challenge_type: str | None = None

@router.post("/verify", response_model=VerifyResponse)
async def verify(request: Request, body: VerifyRequest):
    db = request.app.state.db
    
    # Fetch user baseline
    profile = await db.fetchrow(
        "SELECT * FROM user_profiles WHERE user_pseudonym = $1 AND tenant_id = $2",
        body.user_pseudonym, body.tenant_id
    )
    
    if not profile:
        return VerifyResponse(
            session_id=body.session_id,
            user_pseudonym=body.user_pseudonym,
            risk_score=0.0,
            risk_level="CRITICAL",
            decision="BLOCK",
            breakdown=RiskBreakdown(keystroke=1.0),
            model_version="none"
        )
    
    modality_scores: dict[str, float] = {}
    modality_confs: dict[str, float] = {}
    
    if body.events:
        dwell_times = [e.keyup_ms - e.keydown_ms for e in body.events]
        latencies = [body.events[i+1].keydown_ms - body.events[i].keydown_ms 
                     for i in range(len(body.events)-1)]
        
        features = {
            "dwell_mean": float(np.mean(dwell_times)),
            "dwell_std": float(np.std(dwell_times)),
            "latency_mean": float(np.mean(latencies)) if latencies else 0.0,
            "latency_std": float(np.std(latencies)) if latencies else 0.0,
            "wpm": float((len(body.events) / 5.0) / ((body.events[-1].keydown_ms - body.events[0].keydown_ms) / 60000.0)) if len(body.events) > 1 else 0.0,
            "error_rate": sum(1 for e in body.events if e.key in ("Backspace", "Delete")) / max(1, len(body.events))
        }
        
        baseline = profile.get("baseline_model_params") if profile else None
        if baseline:
            try:
                params = json.loads(baseline) if isinstance(baseline, str) else baseline
                baseline_features = params.get("features", {})
                
                keys = ["dwell_mean", "dwell_std", "latency_mean", "latency_std", "wpm", "error_rate"]
                distances = []
                weights = [0.25, 0.15, 0.25, 0.15, 0.15, 0.05]
                for k, w in zip(keys, weights):
                    b = baseline_features.get(k, 0.0)
                    c = features.get(k, 0.0)
                    denom = max(abs(b), 1.0)
                    rel_diff = abs(c - b) / denom
                    distances.append(w * min(rel_diff, 1.0))
                
                anomaly_score = float(np.sum(distances))
                risk = float(np.clip(anomaly_score * 2.5, 0.0, 1.0))
            except Exception:
                risk = 0.5
        else:
            risk = 0.5
        
        modality_scores["keystroke"] = risk
        modality_confs["keystroke"] = 0.75
        model_version = "baseline_distance"
        
        await db.execute(
            "INSERT INTO behavioral_events (session_id, user_pseudonym, tenant_id, event_type, modality, features) VALUES ($1, $2, $3, 'keystroke', 'keystroke', $4)",
            body.session_id, body.user_pseudonym, body.tenant_id, json.dumps(features)
        )
        
        zk_verified = False
        if baseline and isinstance(baseline, str):
            try:
                params = json.loads(baseline)
                template_arr = np.array(params.get("template", {}).get("template", [0.0] * 6))
                session_arr = np.array([
                    features.get("dwell_mean", 0.0),
                    features.get("dwell_std", 0.0),
                    features.get("latency_mean", 0.0),
                    features.get("latency_std", 0.0),
                    features.get("wpm", 0.0),
                    features.get("error_rate", 0.0),
                ])
                zk = ZKBehavioralProof()
                proof = zk.generate_proof(template_arr, session_arr, threshold=0.5, randomness=os.urandom(16))
                zk_verified = proof.get("is_valid", False)
            except Exception:
                zk_verified = False
    else:
        modality_scores["keystroke"] = 0.0
        modality_confs["keystroke"] = 0.0
        model_version = "none"
        zk_verified = False
    
    if body.mouse_events:
        v_mags = [m.v_mag for m in body.mouse_events if m.v_mag is not None]
        a_mags = [m.a_mag for m in body.mouse_events if m.a_mag is not None]
        straightness = [m.straightness_index for m in body.mouse_events if m.straightness_index is not None]
        jerks = [m.jerk_mag for m in body.mouse_events if m.jerk_mag is not None]

        if v_mags and len(v_mags) > 5:
            v_std = float(np.std(v_mags))
            v_mean = float(np.mean(v_mags))
            v_cv = v_std / max(v_mean, 1.0)  # coefficient of variation
            mean_straight = float(np.mean(straightness)) if straightness else 0.5
            mean_jerk = float(np.mean(jerks)) if jerks else 0.0

            bot_score = 0.0
            if v_cv < 0.15: bot_score += 0.35  # Too constant = suspicious
            if mean_straight > 0.95: bot_score += 0.30  # Too straight = suspicious
            if mean_jerk < 100: bot_score += 0.20  # Too smooth = suspicious
            if v_mean > 5000: bot_score += 0.15  # Too fast = suspicious

            mouse_score = float(np.clip(bot_score, 0.0, 1.0))
        else:
            mouse_score = 0.0

        modality_scores["mouse"] = mouse_score
        modality_confs["mouse"] = 0.6

        await db.execute(
            "INSERT INTO behavioral_events (session_id, user_pseudonym, tenant_id, event_type, modality, features) VALUES ($1, $2, $3, 'mouse', 'mouse', $4)",
            body.session_id, body.user_pseudonym, body.tenant_id,
            json.dumps({"event_count": len(body.mouse_events), "mean_v": float(np.mean(v_mags)) if v_mags else 0.0})
        )
    else:
        modality_scores["mouse"] = 0.0
        modality_confs["mouse"] = 0.0
    
    fusion = SimpleFusion()
    fused = fusion.fuse(modality_scores, modality_confs)
    anomaly_score = fused["score"]
    uncertainty = fused["uncertainty"]
    
    cp = ConformalPredictor(alpha=0.05)
    calib = profile.get("calibration_params") if profile else None
    if calib and "scores" in calib:
        cp.fit(calib["scores"])
    else:
        cp.fit([0.15, 0.22, 0.28, 0.35, 0.18, 0.25, 0.31, 0.38, 0.20, 0.33])
    
    cp_decision, p_value = cp.predict(anomaly_score)
    
    risk_level = "LOW"
    decision = "PASS"
    if anomaly_score > 0.72 or cp_decision == "ANOMALOUS":
        risk_level = "CRITICAL"
        decision = "BLOCK"
    elif anomaly_score > 0.55:
        risk_level = "HIGH"
        decision = "STEP_UP"
    elif anomaly_score > 0.38:
        risk_level = "MEDIUM"
    
    await db.execute(
        """
        INSERT INTO session_aggregates (session_id, user_pseudonym, tenant_id, start_time, keystroke_count, keystroke_wpm, keystroke_error_rate, final_risk_score, risk_level, decision, model_version)
        VALUES ($1, $2, $3, NOW(), $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (session_id) DO NOTHING
        """,
        body.session_id, body.user_pseudonym, body.tenant_id,
        len(body.events),
        modality_scores.get("keystroke", 0.0) * 100,  # approximate WPM proxy
        modality_scores.get("keystroke", 0.0),
        anomaly_score, risk_level, decision, model_version
    )
    
    await db.execute(
        "INSERT INTO audit_log (event_type, user_pseudonym, session_id, decision, risk_score, context) VALUES ('VERIFICATION', $1, $2, $3, $4, $5)",
        body.user_pseudonym, body.session_id, decision, anomaly_score,
        json.dumps({"modality_scores": modality_scores, "fused": fused, "p_value": p_value})
    )
    
    logger.info("verification_complete", user=body.user_pseudonym, risk=anomaly_score, decision=decision, p_value=p_value)
    
    challenge_recommended = risk_level in ("MEDIUM", "HIGH")
    challenge_type = None
    if challenge_recommended:
        from server.risk.challenge_engine import ChallengeEngine
        challenge_type = ChallengeEngine().issue_challenge().challenge_type
    
    return VerifyResponse(
        session_id=body.session_id,
        user_pseudonym=body.user_pseudonym,
        risk_score=round(anomaly_score, 4),
        risk_level=risk_level,
        decision=decision,
        breakdown=RiskBreakdown(
            keystroke=round(modality_scores.get("keystroke", 0.0), 4),
            mouse=round(modality_scores.get("mouse", 0.0), 4)
        ),
        model_version=f"{model_version}_v1",
        p_value=round(p_value, 4),
        conformal_guarantee=cp.coverage_guarantee(),
        zk_verified=zk_verified,
        challenge_recommended=challenge_recommended,
        challenge_type=challenge_type
    )
