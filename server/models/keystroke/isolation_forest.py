import numpy as np
from sklearn.ensemble import IsolationForest
import pickle
import os

class KeystrokeIsolationForest:
    def __init__(self, contamination: float = 0.05):
        self.model = IsolationForest(
            n_estimators=100,
            contamination=contamination,
            random_state=42,
            n_jobs=-1
        )
        self.feature_keys = ["dwell_mean", "dwell_std", "latency_mean", "latency_std", "wpm", "error_rate"]
        self._fitted = False
        
    def _vectorize(self, features: dict) -> np.ndarray:
        return np.array([[features.get(k, 0.0) for k in self.feature_keys]])
        
    def fit(self, feature_list: list[dict]):
        X = np.array([[f.get(k, 0.0) for k in self.feature_keys] for f in feature_list])
        self.model.fit(X)
        self._fitted = True
        
    def predict(self, features: dict) -> float:
        if not self._fitted:
            return 0.1
        vec = self._vectorize(features)
        score = self.model.decision_function(vec)[0]
        return float(0.5 - score * 0.5)
        
    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self.model, f)
            
    def load(self, path: str):
        with open(path, "rb") as f:
            self.model = pickle.load(f)
        self._fitted = True
