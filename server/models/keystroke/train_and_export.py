#!/usr/bin/env python3
"""Train TypeFormer on synthetic data and export to ONNX."""

import os
import sys
import torch
import numpy as np

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from server.models.keystroke.transformer import TypeFormer, KeystrokeDataset, train_typeformer, export_onnx
from server.models.keystroke.synthetic_data import generate_user_sessions, generate_attack_sessions

def main():
    print("=" * 60)
    print("TypeFormer Training Pipeline")
    print("=" * 60)
    
    # Generate training data
    print("\n[1/5] Generating synthetic training data...")
    genuine_sessions = generate_user_sessions(n_sessions=200, events_per_session=80)
    print(f"      Genuine sessions: {len(genuine_sessions)}")
    
    # Combine into dataset
    feature_keys = ["dwell_ms", "flight_ms", "latency_ms", "wpm", "error_rate", "is_error_correction"]
    
    # Train model
    print("\n[2/5] Training TypeFormer...")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"      Device: {device}")
    
    model = train_typeformer(
        sessions=genuine_sessions,
        feature_keys=feature_keys,
        epochs=30,
        batch_size=16,
        lr=1e-3,
        device=device
    )
    print("      Training complete.")
    
    # Test on genuine vs attack
    print("\n[3/5] Evaluating model...")
    attack_sessions = generate_attack_sessions(n_sessions=50, attack_type="uniform")
    attack_sessions_fast = generate_attack_sessions(n_sessions=50, attack_type="fast_bot")
    
    model.eval()
    
    def compute_avg_anomaly(sessions):
        scores = []
        for sess in sessions:
            seq = []
            for evt in sess[:100]:
                vec = [evt.get(k, 0.0) for k in feature_keys]
                seq.append(vec)
            while len(seq) < 100:
                seq.append([0.0] * len(feature_keys))
            x = torch.tensor([seq], dtype=torch.float32).to(device)
            with torch.no_grad():
                score = model.anomaly_score(x).item()
            scores.append(score)
        return np.mean(scores), np.std(scores)
    
    genuine_mean, genuine_std = compute_avg_anomaly(genuine_sessions[:50])
    attack_mean, attack_std = compute_avg_anomaly(attack_sessions)
    attack_fast_mean, attack_fast_std = compute_avg_anomaly(attack_sessions_fast)
    
    print(f"      Genuine MSE:  {genuine_mean:.6f} +/- {genuine_std:.6f}")
    print(f"      Bot MSE:      {attack_mean:.6f} +/- {attack_std:.6f}")
    print(f"      Fast Bot MSE: {attack_fast_mean:.6f} +/- {attack_fast_std:.6f}")
    print(f"      Separation:   {(attack_mean - genuine_mean) / genuine_std:.2f} sigma")
    
    # Save model
    print("\n[4/5] Saving models...")
    model_dir = "/tmp/models"
    os.makedirs(model_dir, exist_ok=True)
    
    pt_path = os.path.join(model_dir, "typeformer.pt")
    torch.save(model.state_dict(), pt_path)
    print(f"      PyTorch: {pt_path}")
    
    # Export ONNX
    print("\n[5/5] Exporting ONNX...")
    onnx_path = os.path.join(model_dir, "typeformer.onnx")
    export_onnx(model, onnx_path, seq_len=100, input_dim=len(feature_keys))
    print(f"      ONNX: {onnx_path}")
    
    print("\n" + "=" * 60)
    print("Pipeline complete. Models ready for inference.")
    print("=" * 60)
    
    return {
        "pt_path": pt_path,
        "onnx_path": onnx_path,
        "genuine_mse": genuine_mean,
        "attack_mse": attack_mean,
        "separation": (attack_mean - genuine_mean) / genuine_std
    }

if __name__ == "__main__":
    result = main()
    sys.exit(0 if result["separation"] > 2.0 else 1)
