import numpy as np

class DifferentialPrivacy:
    def __init__(self, epsilon: float = 1.0, sensitivity: float = 1.0):
        self.epsilon = epsilon
        self.sensitivity = sensitivity
        self.scale = sensitivity / epsilon
        
    def add_laplace_noise(self, value: float) -> float:
        """Add Laplace noise calibrated to epsilon."""
        noise = np.random.laplace(0.0, self.scale)
        return value + noise
        
    def privatize_histogram(self, counts: np.ndarray, bins: int = 20) -> np.ndarray:
        """Add noise to histogram counts."""
        noise = np.random.laplace(0.0, self.scale, size=len(counts))
        noisy = counts + noise
        return np.maximum(noisy, 0)
        
    def privatize_mean(self, values: np.ndarray) -> float:
        """Differentially private mean estimation."""
        n = len(values)
        if n == 0:
            return 0.0
        clipped = np.clip(values, -self.sensitivity, self.sensitivity)
        noisy_sum = np.sum(clipped) + np.random.laplace(0.0, self.scale)
        noisy_count = n + np.random.laplace(0.0, self.scale)
        return noisy_sum / max(1, noisy_count)
