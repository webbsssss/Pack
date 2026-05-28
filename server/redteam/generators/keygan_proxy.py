import numpy as np
from typing import List

class KeyGANSyntheticDetector:
    # Detects GAN-generated keystrokes (too-perfect statistics)
    
    def detect(self, events: List[dict]) -> float:
        """Returns probability that keystrokes are GAN-generated [0, 1]."""
        if len(events) < 10:
            return 0.0
            
        latencies = []
        for i in range(1, len(events)):
            lat = events[i]["keydown_ms"] - events[i-1]["keydown_ms"]
            if lat > 0:
                latencies.append(lat)
                
        if len(latencies) < 5:
            return 0.0
            
        arr = np.array(latencies)
        
        # Higher-order statistics
        skew = self._compute_skew(arr)
        kurt = self._compute_kurtosis(arr)
        entropy = self._shannon_entropy(arr)
        
        # GAN indicators
        gan_score = 0.0
        
        # Kurtosis too close to normal (3)
        if abs(kurt - 3.0) < 1.0:
            gan_score += 0.35
            
        # Skew too close to 0
        if abs(skew) < 0.3:
            gan_score += 0.35
            
        # Entropy too high (uniform distribution)
        # Human typing has clustered modes (fast home row, slow odd keys)
        if entropy > 4.0:
            gan_score += 0.30
            
        return min(1.0, gan_score)
        
    def _compute_skew(self, arr: np.ndarray) -> float:
        n = len(arr)
        if n < 3:
            return 0.0
        mean = np.mean(arr)
        std = np.std(arr)
        if std == 0:
            return 0.0
        return np.mean(((arr - mean) / std) ** 3)
        
    def _compute_kurtosis(self, arr: np.ndarray) -> float:
        n = len(arr)
        if n < 4:
            return 3.0
        mean = np.mean(arr)
        std = np.std(arr)
        if std == 0:
            return 3.0
        return np.mean(((arr - mean) / std) ** 4)
        
    def _shannon_entropy(self, values: np.ndarray) -> float:
        if len(values) == 0:
            return 0.0
        hist, _ = np.histogram(values, bins=15)
        probs = hist / hist.sum()
        probs = probs[probs > 0]
        return -np.sum(probs * np.log2(probs))
