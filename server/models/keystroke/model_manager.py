import os
import json
import numpy as np
import torch
import structlog
from server.models.keystroke.transformer import TypeFormer
from server.models.keystroke.isolation_forest import KeystrokeIsolationForest

logger = structlog.get_logger()

class KeystrokeModelManager:
    def __init__(self, model_dir: str = "/tmp/models"):
        self.model_dir = model_dir
        self.transformer: TypeFormer | None = None
        self.if_model = KeystrokeIsolationForest()
        self.feature_keys = ["dwell_ms", "flight_ms", "latency_ms", "wpm", "error_rate", "is_error_correction"]
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.calibration = self._load_calibration()
        self._load_models()
        
    def _load_calibration(self) -> dict:
        calib_path = os.path.join(self.model_dir, "calibration.json")
        if os.path.exists(calib_path):
            with open(calib_path) as f:
                return json.load(f)
        return {"scale_factor": 0.000056, "p95": 17800.0}
        
    def _load_models(self):
        onnx_path = os.path.join(self.model_dir, "typeformer.onnx")
        if os.path.exists(onnx_path):
            logger.info("loading_onnx_model", path=onnx_path)
            try:
                import onnxruntime as ort
                self.onnx_session = ort.InferenceSession(onnx_path)
                return
            except Exception as e:
                logger.warning("onnx_load_failed", error=str(e))
        pt_path = os.path.join(self.model_dir, "typeformer.pt")
        if os.path.exists(pt_path):
            logger.info("loading_pytorch_model", path=pt_path)
            try:
                self.transformer = TypeFormer(input_dim=len(self.feature_keys)).to(self.device)
                self.transformer.load_state_dict(torch.load(pt_path, map_location=self.device))
                self.transformer.eval()
                return
            except Exception as e:
                logger.warning("pytorch_load_failed", error=str(e))
                
        logger.info("using_isolation_forest_fallback")
        
    def predict(self, events: list[dict]) -> dict:
        features = self._extract_features(events)
        
        if hasattr(self, 'onnx_session'):
            return self._predict_onnx(features)
        elif self.transformer is not None:
            return self._predict_transformer(features)
        else:
            return self._predict_if(features)
            
    def _extract_features(self, events: list[dict]) -> list[list[float]]:
        seq = []
        for evt in events:
            vec = [float(evt.get(k, 0.0)) for k in self.feature_keys]
            seq.append(vec)
        return seq
        
    def _normalize_score(self, raw_mse: float) -> float:
        mean = self.calibration.get("mean", 10000.0)
        std = self.calibration.get("std", 4000.0)
        p95 = self.calibration.get("p95", 17800.0)
        if std < 1e-10:
            return 0.0
        z = (raw_mse - mean) / std
        normalized = 1.0 / (1.0 + np.exp(-0.8 * (z - 1.5)))
        return float(np.clip(normalized, 0.0, 1.0))
        
    def _predict_transformer(self, features: list[list[float]], max_len: int = 100) -> dict:
        seq = features[:max_len]
        if len(seq) < max_len:
            seq.extend([[0.0] * len(self.feature_keys)] * (max_len - len(seq)))
        x = torch.tensor([seq], dtype=torch.float32).to(self.device)
        with torch.no_grad():
            raw_mse = self.transformer.anomaly_score(x).item()
        normalized = self._normalize_score(raw_mse)
        return {"score": normalized, "model": "typeformer", "confidence": 0.85}
        
    def _predict_onnx(self, features: list[list[float]], max_len: int = 100) -> dict:
        seq = features[:max_len]
        if len(seq) < max_len:
            seq.extend([[0.0] * len(self.feature_keys)] * (max_len - len(seq)))
        x = np.array([seq], dtype=np.float32)
        outputs = self.onnx_session.run(None, {"input": x})
        recon = outputs[0]
        raw_mse = np.mean((x - recon) ** 2)
        normalized = self._normalize_score(float(raw_mse))
        return {"score": normalized, "model": "typeformer_onnx", "confidence": 0.9}
        
    def _predict_if(self, features: list[list[float]]) -> dict:
        arr = np.array(features)
        aggregated = {
            "dwell_mean": float(np.mean(arr[:, 0])),
            "dwell_std": float(np.std(arr[:, 0])),
            "latency_mean": float(np.mean(arr[:, 2])),
            "latency_std": float(np.std(arr[:, 2])),
            "wpm": float(np.mean(arr[:, 3])),
            "error_rate": float(np.mean(arr[:, 4])),
        }
        score = self.if_model.predict(aggregated)
        return {"score": score, "model": "isolation_forest", "confidence": 0.6}
