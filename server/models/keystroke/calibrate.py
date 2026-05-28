#!/usr/bin/env python3
"""Calibrate TypeFormer anomaly scores using genuine data distribution."""

import os
import sys
import json
import torch
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from server.models.keystroke.transformer import TypeFormer, KeystrokeDataset
from server.models.keystroke.synthetic_data import generate_user_sessions

def calibrate_model(model_path: str = "/tmp/models/typeformer.pt", 
                    output_path: str = "/tmp/models/calibration.json"):
    device = "cpu"
    model = TypeFormer(input_dim=6).to(device)
    model.load_state_dict(torch.load(model_path, map_location=device))
    model.eval()
    
    # Generate calibration data (same distribution as training)
    calibration_sessions = generate_user_sessions(n_sessions=100, events_per_session=80)
    
    dataset = KeystrokeDataset(calibration_sessions, 
                               feature_keys=["dwell_ms", "flight_ms", "latency_ms", "wpm", "error_rate", "is_error_correction"],
                               max_len=100)
    dataloader = torch.utils.data.DataLoader(dataset, batch_size=16, shuffle=False)
    
    scores = []
    with torch.no_grad():
        for batch in dataloader:
            batch = batch.to(device)
            mse = model.anomaly_score(batch).cpu().numpy()
            scores.extend(mse.tolist())
    
    scores = np.array(scores)
    p95 = np.percentile(scores, 95)
    p99 = np.percentile(scores, 99)
    mean = np.mean(scores)
    std = np.std(scores)
    
    calibration = {
        "mean": float(mean),
        "std": float(std),
        "p95": float(p95),
        "p99": float(p99),
        "scale_factor": float(1.0 / p95) if p95 > 0 else 1.0
    }
    
    with open(output_path, 'w') as f:
        json.dump(calibration, f, indent=2)
    
    print(f"Calibration saved to {output_path}")
    print(f"  Mean MSE: {mean:.4f}")
    print(f"  Std MSE:  {std:.4f}")
    print(f"  P95 MSE:  {p95:.4f}")
    print(f"  P99 MSE:  {p99:.4f}")
    print(f"  Scale:    {calibration['scale_factor']:.6f}")
    
    return calibration

if __name__ == "__main__":
    calibrate_model()
