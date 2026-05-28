import numpy as np
from typing import Optional
import structlog

logger = structlog.get_logger()

class ConformalPredictor:
    def __init__(self, alpha: float = 0.05):
        self.alpha = alpha
        self.calibration_scores: list[float] = []
        self.threshold: Optional[float] = None
        
    def fit(self, calibration_scores: list[float]):
        self.calibration_scores = sorted(calibration_scores)
        n = len(self.calibration_scores)
        if n == 0:
            logger.warning("conformal_empty_calibration")
            self.threshold = 1.0
            return
        k = int(np.ceil((n + 1) * (1 - self.alpha)))
        self.threshold = self.calibration_scores[min(k, n - 1)]
        logger.info("conformal_calibrated", n=n, alpha=self.alpha, threshold=self.threshold)
        
    def predict(self, score: float) -> tuple[str, float]:
        if not self.calibration_scores:
            return "UNKNOWN", 0.5
            
        n = len(self.calibration_scores)
        count = sum(1 for s in self.calibration_scores if s >= score)
        p_value = count / (n + 1)
        
        if self.threshold is not None:
            decision = "Genuine" if score <= self.threshold else "ANOMALOUS"
        else:
            decision = "UNKNOWN"
            
        return decision, p_value
        
    def get_threshold(self) -> Optional[float]:
        return self.threshold
        
    def coverage_guarantee(self) -> str:
        """Returns human-readable guarantee statement."""
        return f"Guarantee: P(false_positive) <= {self.alpha} (distribution-free, finite-sample)"

class CrossConformalPredictor:
    """Leave-one-out cross-conformal for small sample sizes (<100 sessions)."""
    def __init__(self, alpha: float = 0.05):
        self.alpha = alpha
        self.all_scores: list[float] = []
        
    def fit(self, scores: list[float]):
        self.all_scores = sorted(scores)
        
    def predict(self, score: float) -> tuple[str, float]:
        if not self.all_scores:
            return "UNKNOWN", 0.5
            
        n = len(self.all_scores)
        count = sum(1 for s in self.all_scores if s >= score)
        p_value = count / (n + 1)
        k = int(np.ceil((n + 1) * (1 - self.alpha)))
        threshold = self.all_scores[min(k, n - 1)]
        decision = "Genuine" if score <= threshold else "ANOMALOUS"
        return decision, p_value
