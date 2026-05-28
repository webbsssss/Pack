import numpy as np
from typing import List

class RDPSimulator:
    # Simulates remote desktop session artifacts for testing
    
    def generate_keystrokes(self, text: str = "hello world") -> List[dict]:
        """Generate RDP keystrokes with uniform network latency."""
        events = []
        base_time = 0.0
        # RDP adds ~20ms uniform network jitter
        for char in text:
            network_latency = 20.0 + np.random.uniform(-2, 2)
            events.append({
                "key": char,
                "code": f"Key{char.upper()}",
                "keydown_ms": round(base_time, 2),
                "keyup_ms": round(base_time + 100.0 + network_latency, 2)
            })
            base_time += 160.0 + network_latency
        return events
        
    def generate_mouse(self, start: tuple[float, float], 
                      end: tuple[float, float]) -> List[dict]:
        """Generate RDP mouse with teleportation."""
        events = []
        # Instant teleport (no intermediate points)
        events.append({
            "x": start[0], "y": start[1],
            "timestamp": 0.0, "type": "move"
        })
        # Small jitter at destination (RDP artifact)
        for i in range(3):
            events.append({
                "x": end[0] + np.random.normal(0, 1),
                "y": end[1] + np.random.normal(0, 1),
                "timestamp": round(50.0 + i * 16, 2),
                "type": "move"
            })
        return events

class RDPDetector:
    """Detects remote desktop sessions."""
    
    def detect_mouse(self, events: List[dict]) -> float:
        if len(events) < 3:
            return 0.0
            
        # Check for teleportation (large jumps with no intermediate points)
        jumps = 0
        for i in range(1, len(events)):
            dist = np.sqrt(
                (events[i]["x"] - events[i-1]["x"])**2 +
                (events[i]["y"] - events[i-1]["y"])**2
            )
            dt = events[i]["timestamp"] - events[i-1]["timestamp"]
            if dt > 0:
                velocity = dist / dt
                if velocity > 5000:  # Impossibly fast
                    jumps += 1
                    
        jump_ratio = jumps / max(1, len(events) - 1)
        
        # Check for missing curvature (straight lines)
        straight_count = 0
        for i in range(2, len(events)):
            p0 = np.array([events[i-2]["x"], events[i-2]["y"]])
            p1 = np.array([events[i-1]["x"], events[i-1]["y"]])
            p2 = np.array([events[i]["x"], events[i]["y"]])
            
            # Check collinearity
            v1 = p1 - p0
            v2 = p2 - p1
            cross = abs(np.cross(v1, v2))
            if cross < 1.0:
                straight_count += 1
                
        straight_ratio = straight_count / max(1, len(events) - 2)
        
        # Combined score
        score = 0.0
        if jump_ratio > 0.3:
            score += 0.5
        if straight_ratio > 0.8:
            score += 0.3
        if len(events) < 10 and jump_ratio > 0:
            score += 0.2
            
        return min(1.0, score)
        
    def detect_keystrokes(self, events: List[dict]) -> float:
        if len(events) < 5:
            return 0.0
            
        # RDP keystrokes show uniform network jitter
        latencies = []
        for i in range(1, len(events)):
            lat = events[i]["keydown_ms"] - events[i-1]["keydown_ms"]
            if lat > 0:
                latencies.append(lat)
                
        if len(latencies) < 3:
            return 0.0
            
        # Check for clustering around 20ms increments (network buffering)
        residuals = [lat % 20.0 for lat in latencies]
        clustered = sum(1 for r in residuals if r < 3 or r > 17)
        cluster_ratio = clustered / len(residuals)
        
        if cluster_ratio > 0.7:
            return 0.8
        return 0.1
