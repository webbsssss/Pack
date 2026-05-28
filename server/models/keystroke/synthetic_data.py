"""Generate realistic synthetic keystroke data for training."""
import numpy as np
import random

def generate_user_sessions(n_sessions: int = 100, events_per_session: int = 50) -> list[list[dict]]:
    """Generate synthetic keystroke sessions with human-like statistics."""
    sessions = []
    
    base_dwell = np.random.normal(120, 20)
    base_flight = np.random.normal(180, 30)
    base_latency = np.random.normal(300, 40)
    wpm = np.random.normal(60, 10)
    error_rate = max(0.02, np.random.normal(0.05, 0.02))
    
    for _ in range(n_sessions):
        events = []
        current_time = 0.0
        
        for i in range(events_per_session):
            # Add human variability
            dwell = max(50, np.random.normal(base_dwell, base_dwell * 0.15))
            flight = max(30, np.random.normal(base_flight, base_flight * 0.2))
            latency = dwell + flight + np.random.normal(0, 15)
            
            # Occasional hesitation (human trait)
            if random.random() < 0.05:
                latency += np.random.exponential(500)
            
            # Occasional error correction
            is_error = random.random() < error_rate
            key = "Backspace" if is_error else random.choice("abcdefghijklmnopqrstuvwxyz ")
            
            event = {
                "dwell_ms": round(dwell, 2),
                "flight_ms": round(flight, 2),
                "latency_ms": round(latency, 2),
                "wpm": round(wpm + np.random.normal(0, 3), 2),
                "error_rate": round(error_rate + np.random.normal(0, 0.01), 3),
                "is_error_correction": 1.0 if is_error else 0.0,
                "key": key,
                "code": f"Key{key.upper()}" if key != " " else "Space"
            }
            events.append(event)
            current_time += latency
            
        sessions.append(events)
        
    return sessions

def generate_attack_sessions(n_sessions: int = 50, attack_type: str = "uniform") -> list[list[dict]]:
    """Generate synthetic attack sessions."""
    sessions = []
    
    for _ in range(n_sessions):
        events = []
        
        if attack_type == "uniform":
            # Bot: perfectly uniform timing
            for i in range(50):
                events.append({
                    "dwell_ms": 100.0,
                    "flight_ms": 150.0,
                    "latency_ms": 250.0,
                    "wpm": 80.0,
                    "error_rate": 0.0,
                    "is_error_correction": 0.0,
                    "key": "a",
                    "code": "KeyA"
                })
        elif attack_type == "jittered_replay":
            # Slight jitter but still suspicious
            base = 120.0
            for i in range(50):
                noise = np.random.normal(0, 3)  # Very low variance
                events.append({
                    "dwell_ms": round(base + noise, 2),
                    "flight_ms": round(160 + noise, 2),
                    "latency_ms": round(280 + noise, 2),
                    "wpm": 75.0,
                    "error_rate": 0.0,
                    "is_error_correction": 0.0,
                    "key": "a",
                    "code": "KeyA"
                })
        elif attack_type == "fast_bot":
            # Superhuman speed
            for i in range(50):
                events.append({
                    "dwell_ms": 40.0,
                    "flight_ms": 30.0,
                    "latency_ms": 70.0,
                    "wpm": 150.0,
                    "error_rate": 0.0,
                    "is_error_correction": 0.0,
                    "key": "a",
                    "code": "KeyA"
                })
                
        sessions.append(events)
        
    return sessions
