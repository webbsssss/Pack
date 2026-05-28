import random
import time
import hashlib
from typing import Dict, List, Tuple
from dataclasses import dataclass

@dataclass
class Challenge:
    challenge_id: str
    challenge_type: str
    data: Dict
    expected_result: str
    issued_at: float
    expires_at: float

class ChallengeEngine:
    CHALLENGE_TYPES = ["pattern_swipe", "n_back", "reaction_time"]
    
    def __init__(self):
        self.active_challenges: Dict[str, Challenge] = {}
        
    def issue_challenge(self, challenge_type: str | None = None) -> Challenge:
        if challenge_type is None:
            challenge_type = random.choice(self.CHALLENGE_TYPES)
            
        challenge_id = hashlib.sha256(str(time.time()).encode()).hexdigest()[:16]
        issued_at = time.time()
        expires_at = issued_at + 300  # 5 minutes
        
        if challenge_type == "pattern_swipe":
            data, expected = self._generate_pattern_swipe()
        elif challenge_type == "n_back":
            data, expected = self._generate_n_back()
        elif challenge_type == "reaction_time":
            data, expected = self._generate_reaction_time()
        else:
            raise ValueError(f"Unknown challenge type: {challenge_type}")
            
        challenge = Challenge(
            challenge_id=challenge_id,
            challenge_type=challenge_type,
            data=data,
            expected_result=expected,
            issued_at=issued_at,
            expires_at=expires_at
        )
        self.active_challenges[challenge_id] = challenge
        return challenge
        
    def validate_challenge(self, challenge_id: str, response: str) -> Tuple[bool, float]:
        challenge = self.active_challenges.get(challenge_id)
        if not challenge:
            return False, 0.0
            
        if time.time() > challenge.expires_at:
            del self.active_challenges[challenge_id]
            return False, 0.0
            
        is_correct = response == challenge.expected_result
        confidence = 1.0 if is_correct else 0.0
        
        # Cleanup
        del self.active_challenges[challenge_id]
        return is_correct, confidence
        
    def _generate_pattern_swipe(self) -> Tuple[Dict, str]:
        grid_size = 9
        positions = list(range(1, grid_size + 1))
        pattern = random.sample(positions, k=4)
        expected = "-".join(map(str, pattern))
        
        data = {
            "grid_size": 3,
            "highlighted": pattern[:2],  # Show first 2 as hints
            "instruction": "Complete the pattern by swiping the remaining dots in order."
        }
        return data, expected
        
    def _generate_n_back(self) -> Tuple[Dict, str]:
        n = 2
        letters = [random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(8)]
        # Ensure at least one n-back match
        if random.random() > 0.5:
            pos = random.randint(n, len(letters) - 1)
            letters[pos] = letters[pos - n]
            
        expected = "yes" if any(letters[i] == letters[i-n] for i in range(n, len(letters))) else "no"
        
        data = {
            "sequence": letters,
            "n": n,
            "instruction": "Did any letter match the letter shown 2 positions ago? (yes/no)"
        }
        return data, expected
        
    def _generate_reaction_time(self) -> Tuple[Dict, str]:
        target_delay = random.randint(1500, 3000)
        expected = str(target_delay)
        
        data = {
            "instruction": "Click as soon as the screen turns green.",
            "target_delay_ms": target_delay,
            "warning": "Bots typically react in <100ms. Humans take 200-400ms."
        }
        return data, expected

class AdaptivePolicyEngine:
    def __init__(self):
        self.weights = {
            "PASS": [0.0, 0.1, 0.3, 0.0],
            "STEP_UP": [0.5, 0.0, 0.0, 0.2],
            "BLOCK": [0.8, 0.0, 0.0, 0.5],
        }
        self.learning_rate = 0.01
        
    def decide(self, context: Dict) -> str:
        features = [
            context.get("risk_score", 0.5),
            context.get("time_of_day", 12) / 24.0,
            context.get("device_trust", 0.5),
            min(context.get("transaction_value_usd", 0) / 10000.0, 1.0)
        ]
        
        scores = {}
        for action, weights in self.weights.items():
            score = sum(w * f for w, f in zip(weights, features))
            scores[action] = score
            
        if random.random() < 0.1:
            return random.choice(list(self.weights.keys()))
            
        return max(scores, key=scores.get)
        
    def update(self, context: Dict, action: str, reward: float):
        features = [
            context.get("risk_score", 0.5),
            context.get("time_of_day", 12) / 24.0,
            context.get("device_trust", 0.5),
            min(context.get("transaction_value_usd", 0) / 10000.0, 1.0)
        ]
        
        if action in self.weights:
            for i in range(len(self.weights[action])):
                self.weights[action][i] += self.learning_rate * reward * features[i]
                self.weights[action][i] = max(-1.0, min(1.0, self.weights[action][i]))
