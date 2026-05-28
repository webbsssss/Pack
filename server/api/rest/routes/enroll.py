from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from typing import List
import uuid
import json
import structlog
import numpy as np
from server.security.cancelable_transform import CancelableTransform
from server.security.differential_privacy import DifferentialPrivacy

router = APIRouter()
logger = structlog.get_logger()

class KeystrokeEvent(BaseModel):
    key: str
    code: str
    keydown_ms: float
    keyup_ms: float

class EnrollmentRequest(BaseModel):
    user_pseudonym: str = Field(..., min_length=3, max_length=64)
    tenant_id: str = "default"
    calibration_events: List[KeystrokeEvent] = Field(..., min_length=10)

class EnrollmentResponse(BaseModel):
    user_pseudonym: str
    template_id: str
    enrollment_quality_score: float
    status: str
    message: str

@router.post("/enroll", response_model=EnrollmentResponse)
async def enroll(request: Request, body: EnrollmentRequest):
    db = request.app.state.db
    template_id = str(uuid.uuid4())
    
    dwell_times = [e.keyup_ms - e.keydown_ms for e in body.calibration_events]
    latencies = [body.calibration_events[i+1].keydown_ms - body.calibration_events[i].keydown_ms 
                 for i in range(len(body.calibration_events)-1)]
    
    feature_vector = np.array([
        float(np.mean(dwell_times)) if dwell_times else 0.0,
        float(np.std(dwell_times)) if dwell_times else 0.0,
        float(np.mean(latencies)) if latencies else 0.0,
        float(np.std(latencies)) if latencies else 0.0,
        float(len(body.calibration_events)),
        float(sum(1 for e in body.calibration_events if e.key in ("Backspace", "Delete")) / max(1, len(body.calibration_events))),
    ])
    
    transform = CancelableTransform(dim=16)
    template = transform.transform(feature_vector)
    template_json = json.dumps({
        "template": template.tolist(),
        "transform": transform.serialize()
    })
    
    raw_quality = min(1.0, len(body.calibration_events) / 500)
    dp = DifferentialPrivacy(epsilon=2.0, sensitivity=1.0)
    quality_score = max(0.0, min(1.0, dp.add_laplace_noise(raw_quality)))
    
    await db.execute(
        """
        INSERT INTO user_profiles (user_pseudonym, tenant_id, enrollment_status, enrollment_quality_score, enrollment_session_count, first_enrollment_at, last_enrollment_at)
        VALUES ($1, $2, 'active', $3, 1, NOW(), NOW())
        ON CONFLICT (user_pseudonym) DO UPDATE SET
            enrollment_quality_score = GREATEST(user_profiles.enrollment_quality_score, EXCLUDED.enrollment_quality_score),
            enrollment_session_count = user_profiles.enrollment_session_count + 1,
            last_enrollment_at = NOW(),
            updated_at = NOW()
        """,
        body.user_pseudonym,
        body.tenant_id,
        quality_score
    )
    
    session_id = uuid.uuid4()
    for event in body.calibration_events:
        features = json.dumps({
            "dwell_ms": event.keyup_ms - event.keydown_ms,
            "code": event.code
        })
        await db.execute(
            "INSERT INTO behavioral_events (session_id, user_pseudonym, tenant_id, event_type, modality, features) VALUES ($1, $2, $3, 'keystroke', 'keystroke', $4)",
            session_id, body.user_pseudonym, body.tenant_id, features
        )
    
    baseline_features = {
        "dwell_mean": float(np.mean(dwell_times)),
        "dwell_std": float(np.std(dwell_times)),
        "latency_mean": float(np.mean(latencies)) if latencies else 0.0,
        "latency_std": float(np.std(latencies)) if latencies else 0.0,
        "wpm": float((len(body.calibration_events) / 5.0) / ((body.calibration_events[-1].keydown_ms - body.calibration_events[0].keydown_ms) / 60000.0)) if len(body.calibration_events) > 1 else 0.0,
        "error_rate": float(sum(1 for e in body.calibration_events if e.key in ("Backspace", "Delete")) / max(1, len(body.calibration_events))),
        "event_count": len(body.calibration_events),
    }
    baseline_json = json.dumps({"template": template_json, "features": baseline_features})
    await db.execute(
        "UPDATE user_profiles SET baseline_model_params = $1 WHERE user_pseudonym = $2",
        baseline_json, body.user_pseudonym
    )
    
    await db.execute(
        "INSERT INTO audit_log (event_type, user_pseudonym, decision, risk_score, context) VALUES ('ENROLLMENT', $1, 'PASS', $2, $3)",
        body.user_pseudonym, quality_score, json.dumps({"template_id": template_id, "session_id": str(session_id), "cancelable": True})
    )
    
    logger.info("enrollment_complete", user=body.user_pseudonym, quality=quality_score)
    
    return EnrollmentResponse(
        user_pseudonym=body.user_pseudonym,
        template_id=template_id,
        enrollment_quality_score=quality_score,
        status="active",
        message="Enrollment successful. Minimum 5 sessions recommended for robust baseline."
    )
