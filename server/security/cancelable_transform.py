import numpy as np
import hashlib
import os
from typing import Tuple

class CancelableTransform:
    def __init__(self, dim: int, salt: bytes | None = None):
        self.dim = dim
        self.salt = salt or os.urandom(32)
        rng = np.random.RandomState(int(hashlib.sha256(self.salt).hexdigest()[:8], 16))
        Q, _ = np.linalg.qr(rng.randn(dim, dim))
        self.R = Q  # Orthonormal matrix
        
    def transform(self, feature_vector: np.ndarray) -> np.ndarray:
        """Apply irreversible cancelable transform."""
        if len(feature_vector) != self.dim:
            vec = np.zeros(self.dim)
            n = min(len(feature_vector), self.dim)
            vec[:n] = feature_vector[:n]
            feature_vector = vec
        projected = self.R @ feature_vector
        return np.sign(projected).astype(np.int8)
        
    def compare(self, template_a: np.ndarray, template_b: np.ndarray) -> float:
        """Hamming distance between two cancelable templates."""
        return np.mean(template_a == template_b)
        
    def revoke(self) -> "CancelableTransform":
        """Generate new transform; old templates invalidated."""
        return CancelableTransform(self.dim, os.urandom(32))
        
    def serialize(self) -> dict:
        return {
            "dim": self.dim,
            "salt": self.salt.hex(),
            "R": self.R.tolist()
        }
        
    @classmethod
    def deserialize(cls, data: dict) -> "CancelableTransform":
        inst = cls.__new__(cls)
        inst.dim = data["dim"]
        inst.salt = bytes.fromhex(data["salt"])
        inst.R = np.array(data["R"])
        return inst
