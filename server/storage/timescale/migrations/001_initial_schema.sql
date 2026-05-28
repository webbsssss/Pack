CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE behavioral_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL,
    user_pseudonym TEXT NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    timestamp_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_type TEXT NOT NULL CHECK (event_type IN ('keystroke', 'mouse', 'touch', 'scroll', 'gaze', 'hmog', 'cognitive')),
    modality TEXT NOT NULL,
    context JSONB NOT NULL DEFAULT '{}',
    features JSONB NOT NULL,
    privacy_flags JSONB NOT NULL DEFAULT '{}',
    ingestion_time TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_behavioral_events_session ON behavioral_events (session_id, timestamp_utc DESC);
CREATE INDEX idx_behavioral_events_user ON behavioral_events (user_pseudonym, timestamp_utc DESC);
CREATE INDEX idx_behavioral_events_tenant ON behavioral_events (tenant_id, timestamp_utc DESC);
CREATE INDEX idx_behavioral_events_modality ON behavioral_events (modality, timestamp_utc DESC);

CREATE TABLE session_aggregates (
    session_id UUID PRIMARY KEY,
    user_pseudonym TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ,
    duration_seconds DOUBLE PRECISION,
    keystroke_count INTEGER DEFAULT 0,
    keystroke_wpm DOUBLE PRECISION,
    keystroke_error_rate DOUBLE PRECISION,
    keystroke_latency_mean DOUBLE PRECISION,
    keystroke_latency_std DOUBLE PRECISION,
    keystroke_entropy DOUBLE PRECISION,
    mouse_event_count INTEGER DEFAULT 0,
    mouse_path_length DOUBLE PRECISION,
    mouse_straightness_index DOUBLE PRECISION,
    mouse_mean_velocity DOUBLE PRECISION,
    mouse_mean_acceleration DOUBLE PRECISION,
    mouse_mean_curvature DOUBLE PRECISION,
    final_risk_score DOUBLE PRECISION,
    risk_level TEXT CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    decision TEXT CHECK (decision IN ('PASS', 'STEP_UP', 'BLOCK', 'LOCKOUT')),
    model_version TEXT,
    shap_explanation JSONB,
    drift_detected BOOLEAN DEFAULT FALSE,
    drift_features TEXT[],
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_session_aggregates_user ON session_aggregates (user_pseudonym, start_time DESC);
CREATE INDEX idx_session_aggregates_risk ON session_aggregates (risk_level, start_time DESC);

CREATE TABLE user_profiles (
    user_pseudonym TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    enrollment_status TEXT NOT NULL DEFAULT 'incomplete' CHECK (enrollment_status IN ('incomplete', 'active', 'suspended', 'revoked')),
    enrollment_quality_score DOUBLE PRECISION CHECK (enrollment_quality_score BETWEEN 0 AND 1),
    enrollment_session_count INTEGER DEFAULT 0,
    first_enrollment_at TIMESTAMPTZ,
    last_enrollment_at TIMESTAMPTZ,
    template_storage_key TEXT,
    template_encryption_version TEXT DEFAULT 'AES256-GCM-v1',
    baseline_model_params JSONB,
    calibration_params JSONB,
    typical_time_of_day INT4RANGE,
    typical_device_fingerprint_hashes TEXT[],
    current_anomaly_threshold DOUBLE PRECISION DEFAULT 0.7,
    historical_fp_rate DOUBLE PRECISION DEFAULT 0.05,
    last_drift_detected_at TIMESTAMPTZ,
    adaptation_buffer_size INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_user_profiles_tenant ON user_profiles (tenant_id, enrollment_status);

CREATE TABLE audit_log (
    log_id BIGSERIAL PRIMARY KEY,
    timestamp_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_type TEXT NOT NULL CHECK (event_type IN ('ENROLLMENT', 'VERIFICATION', 'STEP_UP', 'BLOCK', 'LOCKOUT', 'DRIFT_ALERT', 'TEMPLATE_UPDATE', 'DELETION')),
    user_pseudonym TEXT NOT NULL,
    session_id UUID,
    decision TEXT,
    risk_score DOUBLE PRECISION,
    model_version TEXT,
    feature_hash TEXT,
    context JSONB
);

CREATE INDEX idx_audit_log_user ON audit_log (user_pseudonym, timestamp_utc DESC);
CREATE INDEX idx_audit_log_event ON audit_log (event_type, timestamp_utc DESC);
