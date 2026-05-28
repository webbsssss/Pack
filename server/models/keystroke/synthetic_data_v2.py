"""Generate synthetic keystroke data matching actual feature distributions."""
import numpy as np
import random

def generate_user_sessions_v2(n_sessions: int = 200, events_per_session: int = 50) -> list[list[dict]]:
    """Generate synthetic keystroke sessions with realistic statistics."""
    sessions = []
    
    for _ in range(n_sessions):
        # Per-user baseline with variation
        base_dwell = np.random.normal(100, 25)     # ms
        base_flight = np.random.normal(70, 20)      # ms
        base_wpm = np.random.normal(65, 12)
        error_rate = max(0.01, np.random.normal(0.04, 0.015))
        
        events = []
        current_time = 0.0
        
        for i in range(events_per_session):
            # Realistic human variability
            dwell = max(50, np.random.normal(base_dwell, base_dwell * 0.2))
            flight = max(20, np.random.normal(base_flight, base_flight * 0.25))
            
            # Occasional hesitation
            if random.random() < 0.03:
                flight += np.random.exponential(300)
            
            # Occasional burst typing (fast home row)
            if random.random() < 0.1:
                dwell *= 0.7
                flight *= 0.6
            
            keydown = current_time
            keyup = current_time + dwell
            next_keydown = keyup + flight
            latency = next_keydown - keydown
            
            is_error = random.random() < error_rate
            key = "Backspace" if is_error else random.choice("abcdefghijklmnopqrstuvwxyz ")
            
            event = {
                "dwell_ms": round(dwell, 2),
                "flight_ms": round(flight, 2),
                "latency_ms": round(latency, 2),
                "wpm": round(base_wpm + np.random.normal(0, 5), 2),
                "error_rate": round(error_rate + np.random.normal(0, 0.005), 3),
                "is_error_correction": 1.0 if is_error else 0.0,
                "key": key,
                "code": f"Key{key.upper()}" if key != " " else "Space"
            }
            events.append(event)
            current_time = next_keydown
            
        sessions.append(events)
        
    return sessions

def generate_attack_sessions_v2(n_sessions: int = 50, attack_type: str = "uniform") -> list[list[dict]]:
    """Generate synthetic attack sessions."""
    sessions = []
    
    for _ in range(n_sessions):
        events = []
        
        if attack_type == "uniform":
            for i in range(50):
                events.append({
                    "dwell_ms": 100.0,
                    "flight_ms": 60.0,
                    "latency_ms": 160.0,
                    "wpm": 80.0,
                    "error_rate": 0.0,
                    "is_error_correction": 0.0,
                    "key": "a",
                    "code": "KeyA"
                })
        elif attack_type == "fast_bot":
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
