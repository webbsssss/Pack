import numpy as np
from typing import List, Tuple

class BezierBotGenerator:
    def __init__(self, control_points: int = 3):
        self.control_points = control_points
        
    def quadratic_bezier(self, p0: Tuple[float, float], p1: Tuple[float, float], 
                         p2: Tuple[float, float], n_points: int = 50) -> List[Tuple[float, float]]:
        """Generate points along quadratic Bezier curve."""
        points = []
        for t in np.linspace(0, 1, n_points):
            x = (1-t)**2 * p0[0] + 2*(1-t)*t * p1[0] + t**2 * p2[0]
            y = (1-t)**2 * p0[1] + 2*(1-t)*t * p1[1] + t**2 * p2[1]
            points.append((x, y))
        return points
        
    def cubic_bezier(self, p0: Tuple[float, float], p1: Tuple[float, float],
                     p2: Tuple[float, float], p3: Tuple[float, float], 
                     n_points: int = 50) -> List[Tuple[float, float]]:
        """Generate points along cubic Bezier curve."""
        points = []
        for t in np.linspace(0, 1, n_points):
            x = (1-t)**3 * p0[0] + 3*(1-t)**2*t * p1[0] + 3*(1-t)*t**2 * p2[0] + t**3 * p3[0]
            y = (1-t)**3 * p0[1] + 3*(1-t)**2*t * p1[1] + 3*(1-t)*t**2 * p2[1] + t**3 * p3[1]
            points.append((x, y))
        return points
        
    def generate_trajectory(self, start: Tuple[float, float], end: Tuple[float, float],
                           screen_width: float = 1920, screen_height: float = 1080) -> List[dict]:
        """Generate a bot-like mouse trajectory."""
        # Control points slightly offset from midpoint
        mid_x = (start[0] + end[0]) / 2 + np.random.normal(0, 50)
        mid_y = (start[1] + end[1]) / 2 + np.random.normal(0, 50)
        
        points = self.quadratic_bezier(start, (mid_x, mid_y), end, n_points=40)
        
        # Add perfectly uniform timing (bot signature)
        dt = 16.0  # 60Hz exactly
        events = []
        for i, (x, y) in enumerate(points):
            events.append({
                "x": round(x, 2),
                "y": round(y, 2),
                "timestamp": round(i * dt, 2),
                "type": "move"
            })
        return events
        
    def generate_keystrokes(self, text: str = "the quick brown fox") -> List[dict]:
        """Generate keystrokes with suspiciously uniform timing."""
        events = []
        base_time = 0.0
        # Uniform 150ms between keys (too regular for human)
        for char in text:
            events.append({
                "key": char,
                "code": f"Key{char.upper()}",
                "keydown_ms": round(base_time, 2),
                "keyup_ms": round(base_time + 80.0, 2)
            })
            base_time += 150.0
        return events

class BezierBotDetector:
    """Detects Bezier-generated trajectories via curvature entropy analysis."""
    
    def detect(self, trajectory: List[dict]) -> float:
        """Returns bot probability [0, 1]. Higher = more likely bot."""
        if len(trajectory) < 5:
            return 0.0
            
        # Extract curvature
        curvatures = []
        for i in range(2, len(trajectory)):
            p0 = np.array([trajectory[i-2]["x"], trajectory[i-2]["y"]])
            p1 = np.array([trajectory[i-1]["x"], trajectory[i-1]["y"]])
            p2 = np.array([trajectory[i]["x"], trajectory[i]["y"]])
            
            v1 = p1 - p0
            v2 = p2 - p1
            
            cross = np.cross(v1, v2)
            v1_mag = np.linalg.norm(v1)
            v2_mag = np.linalg.norm(v2)
            
            if v1_mag > 0 and v2_mag > 0:
                curvature = abs(cross) / (v1_mag * v2_mag * v2_mag)
                curvatures.append(curvature)
                
        if len(curvatures) < 3:
            return 0.0
            
        # Human: log-normal distribution (high entropy)
        # Bezier: low entropy, concentrated around mean
        log_curv = np.log(np.array(curvatures) + 1e-10)
        entropy = self._shannon_entropy(log_curv)
        
        # Normalize: low entropy → bot
        # Typical human entropy: 2.5-4.0
        # Typical bot entropy: 0.5-1.5
        if entropy < 1.5:
            return 0.9
        elif entropy < 2.0:
            return 0.6
        else:
            return 0.1
            
    def _shannon_entropy(self, values: np.ndarray) -> float:
        if len(values) == 0:
            return 0.0
        # Discretize into bins
        hist, _ = np.histogram(values, bins=20)
        probs = hist / hist.sum()
        probs = probs[probs > 0]
        return -np.sum(probs * np.log2(probs))
