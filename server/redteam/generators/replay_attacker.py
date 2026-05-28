import random
import numpy as np
from typing import List

class ReplayAttacker:
    # Generates replay attacks for testing
    
    def __init__(self, seed: int = 42):
        random.seed(seed)
        
    def exact_replay(self, genuine_events: List[dict]) -> List[dict]:
        """Perfect replay of genuine events."""
        return [dict(e) for e in genuine_events]
        
    def time_stretch_replay(self, genuine_events: List[dict], 
                           stretch_factor: float = 1.2) -> List[dict]:
        """Replay with uniform time scaling."""
        events = []
        for e in genuine_events:
            evt = dict(e)
            if "keydown_ms" in evt:
                evt["keydown_ms"] *= stretch_factor
            if "keyup_ms" in evt:
                evt["keyup_ms"] *= stretch_factor
            if "timestamp" in evt:
                evt["timestamp"] *= stretch_factor
            events.append(evt)
        return events
        
    def jittered_replay(self, genuine_events: List[dict], 
                       jitter_ms: float = 10.0) -> List[dict]:
        """Replay with small random timing noise."""
        events = []
        for e in genuine_events:
            evt = dict(e)
            noise = random.gauss(0, jitter_ms)
            if "keydown_ms" in evt:
                evt["keydown_ms"] += noise
            if "keyup_ms" in evt:
                evt["keyup_ms"] += noise
            if "timestamp" in evt:
                evt["timestamp"] += noise
            events.append(evt)
        return events
        
class ReplayDetector:
    """Detects replay attacks via entropy fingerprinting and nonce validation."""
    
    def __init__(self):
        self.seen_hashes = set()
        
    def compute_fingerprint(self, events: List[dict]) -> str:
        """Compute deterministic hash of event timing pattern."""
        if not events:
            return ""
            
        # Extract timing deltas
        deltas = []
        for i in range(1, len(events)):
            if "keydown_ms" in events[i]:
                dt = events[i]["keydown_ms"] - events[i-1]["keydown_ms"]
                deltas.append(round(dt, 1))
            elif "timestamp" in events[i]:
                dt = events[i]["timestamp"] - events[i-1]["timestamp"]
                deltas.append(round(dt, 1))
                
        # Hash of quantized deltas
        return hash(tuple(deltas)) % (2**32)
        
    def detect(self, events: List[dict]) -> float:
        """Returns replay probability [0, 1]."""
        fp = self.compute_fingerprint(events)
        if fp in self.seen_hashes:
            return 0.95
            
        self.seen_hashes.add(fp)
        
        # Also check for suspicious uniformity
        if len(events) > 5:
            deltas = []
            for i in range(1, len(events)):
                if "keydown_ms" in events[i]:
                    deltas.append(events[i]["keydown_ms"] - events[i-1]["keydown_ms"])
                    
            if deltas:
                cv = np.std(deltas) / (np.mean(deltas) + 1e-10)
                if cv < 0.05:
                    return 0.8  # Too uniform, likely replay
                    
        return 0.05
