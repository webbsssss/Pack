#!/usr/bin/env python3
"""Train TypeFormer on keystroke enrollment data from PostgreSQL."""

import os
import sys
import json
import torch
import asyncio
import asyncpg
from server.models.keystroke.transformer import train_typeformer, export_onnx, TypeFormer

async def fetch_sessions(dsn: str) -> list[list[dict]]:
    conn = await asyncpg.connect(dsn)
    rows = await conn.fetch(
        "SELECT session_id, features FROM behavioral_events WHERE event_type = 'keystroke' ORDER BY session_id, timestamp_utc"
    )
    await conn.close()
    
    sessions: dict[str, list[dict]] = {}
    for row in rows:
        sid = str(row["session_id"])
        features = json.loads(row["features"]) if isinstance(row["features"], str) else row["features"]
        sessions.setdefault(sid, []).append(features)
    
    return list(sessions.values())

def main():
    dsn = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/biometrics")
    sessions = asyncio.run(fetch_sessions(dsn))
    
    if len(sessions) < 10:
        print(f"Not enough sessions for training (found {len(sessions)}). Enroll more users first.")
        sys.exit(1)
        
    print(f"Training TypeFormer on {len(sessions)} sessions...")
    model = train_typeformer(sessions, epochs=50, batch_size=8)
    
    os.makedirs("/tmp/models", exist_ok=True)
    torch.save(model.state_dict(), "/tmp/models/typeformer.pt")
    export_onnx(model, "/tmp/models/typeformer.onnx")
    print("Training complete. Models saved to /tmp/models/")

if __name__ == "__main__":
    main()
