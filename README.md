# Behavioral Biometrics Engine

Continuous auth using keystroke + mouse dynamics. Learns your typing pattern and mouse behavior. If someone else tries to use your account, the system catches it.

## What it does

Enroll by typing a passphrase. The system builds a baseline of your dwell time, flight time, and mouse kinematics. On verification, it compares new behavior against the baseline and returns a risk score. High risk triggers a step-up challenge or blocks access.

## Features

- **Keystroke dynamics**: Dwell time, flight time, digraph latency, WPM, error rate
- **Mouse behavior**: Velocity, acceleration, curvature, straightness index
- **Transformer anomaly detection**: TypeFormer autoencoder for keystroke sequences
- **Conformal prediction**: Distribution-free false positive rate guarantees
- **Bot detection**: Bezier bots, replay attacks, puppeteer, RDP artifacts
- **Cancelable templates**: Revocable biometric templates via BioHashing
- **Active auth**: Pattern swipe, N-back, reaction time challenges
- **Multi-modal fusion**: Mixture of Experts with uncertainty weighting

## Architecture

```
Browser Sensors (TS) -> FastAPI -> TypeFormer / ST-GNN / Bot Detector
                                    |
                              MoE Fusion + Conformal Predictor
                                    |
                           PostgreSQL + Redis + Kafka (optional)
```

## Quick Start

```bash
# Clone and start everything
docker-compose up -d

# The API will be on http://localhost:8080
# Open client/index.html in a browser for the demo
```

Or run locally:

```bash
# Start PostgreSQL and Redis
docker run -d --name bb-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:15-alpine
docker run -d --name bb-cache -p 6379:6379 redis:7-alpine

# Apply migrations
cat server/storage/timescale/migrations/001_initial_schema.sql | docker exec -i bb-db psql -U postgres -d biometrics

# Install and run
cd server && pip install -e ".[dev]"
uvicorn server.api.rest.app:app --host 0.0.0.0 --port 8080 --reload
```

## Demo

Open `client/index.html` in a browser. Type the passphrase, click **Enroll** to capture baseline, then **Verify** to test authentication. Try typing differently (faster, with errors) to see risk scores change.

## API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/v1/enroll` | POST | Enroll user with calibration keystrokes |
| `/v1/verify` | POST | Verify session with keystroke + mouse events |
| `/v1/challenge/issue` | POST | Issue active auth challenge |
| `/v1/challenge/validate` | POST | Validate challenge response |
| `/v1/redteam/evaluate` | POST | Run adversarial benchmark |

Example:

```bash
curl -X POST http://localhost:8080/v1/enroll \
  -H "Content-Type: application/json" \
  -d '{"user_pseudonym":"demo","calibration_events":[{"key":"h","code":"KeyH","keydown_ms":0,"keyup_ms":100},...]}'
```

## Models

| Model | Purpose | Status |
|-------|---------|--------|
| TypeFormer | Transformer autoencoder for keystroke anomaly detection | Trained + ONNX exported |
| ST-GNN | Spatio-temporal GNN for mouse trajectory analysis | Implemented |
| Bot Detector | ResNet-18 on heatmap + MLP on kinematic stats | Implemented |
| MoE Fusion | Context-aware modality weighting | Implemented |
| Isolation Forest | Baseline fallback when no deep model | Working |

## Red Team

7 synthetic attack generators with detection:

1. **Bezier Bot** - Smooth mouse curves (detected via curvature entropy)
2. **KeyGAN** - Overly uniform keystroke statistics (skew/kurtosis check)
3. **Stealth Puppeteer** - Missing micro-jitter, uniform velocity
4. **Replay** - Exact/jittered replay (entropy fingerprinting)
5. **RDP** - Teleportation artifacts, straight-line mouse
6. **Uniform Bot** - Perfectly uniform timing
7. **Fast Bot** - Superhuman typing speed

## Privacy

- **Cancelable templates**: BioHashing with per-user random orthonormal matrices. Templates can be revoked and reissued.
- **Differential privacy**: Laplace noise on aggregated statistics.
- **ZKP (PoC)**: Hash-commitment based proof of template membership.

## Deployment

```bash
# Docker Compose (local)
docker-compose up -d

# Kubernetes (production)
kubectl apply -f infra/k8s/
```

See `infra/k8s/` for deployment, service, and HPA manifests.

## Tech Stack

- **API**: FastAPI, Pydantic, asyncpg, redis-py
- **ML**: PyTorch, scikit-learn, ONNX
- **Client**: TypeScript, Web APIs (Keyboard, Mouse)
- **DB**: PostgreSQL (JSONB for flexible features)
- **Cache**: Redis
- **Infra**: Docker, Kubernetes, Prometheus/Grafana

## Project Structure

```
├── server/
│   ├── api/rest/           # FastAPI routes (enroll, verify, challenge, redteam)
│   ├── models/             # TypeFormer, ST-GNN, Bot Detector, MoE
│   ├── security/           # Cancelable transforms, DP, ZKP
│   ├── risk/               # Challenge engine, adaptive policy
│   ├── redteam/            # Attack generators + detectors
│   ├── streaming/kafka/    # Event producer/consumer
│   └── tests/              # Integration tests
├── client/
│   ├── src/sensors/        # KeystrokeSensor, MouseSensor (TypeScript)
│   └── src/extractors/     # Rust/WASM feature extraction
├── infra/
│   ├── k8s/                # Deployment, Service, HPA
│   └── monitoring/         # Prometheus config
└── docker-compose.yml
```

## Known Issues

- TypeFormer is trained on synthetic data — accuracy is demo-grade, not production-grade
- WASM extractor not built (needs `wasm-pack`)
- FIDO2 is a stub — needs `py_webauthn` for real attestation
- K8s manifests need registry + secrets before deploying

Built for a security showcase. The core distance-based matching and heuristic bot detection work well for demos.
