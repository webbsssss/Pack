import json
import asyncio
from typing import List, Dict
import structlog

from server.redteam.generators.bezier_bot import BezierBotGenerator, BezierBotDetector
from server.redteam.generators.keygan_proxy import KeyGANSyntheticDetector
from server.redteam.generators.stealth_puppeteer import StealthPuppeteerDetector
from server.redteam.generators.replay_attacker import ReplayAttacker, ReplayDetector
from server.redteam.generators.rdp_simulator import RDPSimulator, RDPDetector

logger = structlog.get_logger()

class RedTeamBenchmark:
    ATTACK_TYPES = [
        "naive_replay",
        "time_stretch_replay", 
        "jittered_replay",
        "bezier_bot",
        "keygan_synthetic",
        "stealth_puppeteer",
        "rdp_session"
    ]
    
    def __init__(self, api_base_url: str = "http://localhost:8081/v1"):
        self.api_base = api_base_url
        self.replay_detector = ReplayDetector()
        self.bezier_detector = BezierBotDetector()
        self.keygan_detector = KeyGANSyntheticDetector()
        self.stealth_detector = StealthPuppeteerDetector()
        self.rdp_detector = RDPDetector()
        
    async def run_attack(self, attack_type: str, target_user: str = "demo_user") -> Dict:
        """Run a single attack and measure detection rate."""
        import httpx
        
        # Generate attack payload
        payload = self._generate_attack_payload(attack_type)
        payload["user_pseudonym"] = target_user
        payload["tenant_id"] = "default"
        
        # Send to API
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(f"{self.api_base}/verify", json=payload)
                result = resp.json()
            except Exception as e:
                logger.error("attack_request_failed", attack=attack_type, error=str(e))
                return {"attack": attack_type, "success": False, "error": str(e)}
        
        # Evaluate detection
        detection = self._evaluate_detection(attack_type, payload, result)
        
        return {
            "attack": attack_type,
            "success": True,
            "api_risk_score": result.get("risk_score", 0),
            "api_decision": result.get("decision", "UNKNOWN"),
            "detection_rate": detection["score"],
            "detection_method": detection["method"],
            "blocked": result.get("decision") in ("BLOCK", "STEP_UP")
        }
        
    def _generate_attack_payload(self, attack_type: str) -> Dict:
        """Generate synthetic attack data."""
        if attack_type == "bezier_bot":
            bot = BezierBotGenerator()
            return {
                "events": bot.generate_keystrokes(),
                "mouse_events": bot.generate_trajectory((100, 100), (800, 600))
            }
        elif attack_type == "keygan_synthetic":
            # Generate overly uniform keystrokes
            events = []
            for i, char in enumerate("syntheticattack"):
                events.append({
                    "key": char,
                    "code": f"Key{char.upper()}",
                    "keydown_ms": i * 150.0,
                    "keyup_ms": i * 150.0 + 80.0
                })
            return {"events": events, "mouse_events": []}
        elif attack_type == "rdp_session":
            rdp = RDPSimulator()
            return {
                "events": rdp.generate_keystrokes(),
                "mouse_events": rdp.generate_mouse((100, 100), (800, 600))
            }
        elif attack_type == "naive_replay":
            # Replay exact pattern
            replay = ReplayAttacker()
            genuine = [
                {"key":"h","code":"KeyH","keydown_ms":0.0,"keyup_ms":100.0},
                {"key":"e","code":"KeyE","keydown_ms":150.0,"keyup_ms":220.0},
                {"key":"l","code":"KeyL","keydown_ms":280.0,"keyup_ms":350.0},
            ]
            return {"events": replay.exact_replay(genuine), "mouse_events": []}
        else:
            # Default: basic uniform keystrokes
            events = []
            for i, char in enumerate("attacktest"):
                events.append({
                    "key": char,
                    "code": f"Key{char.upper()}",
                    "keydown_ms": i * 160.0,
                    "keyup_ms": i * 160.0 + 90.0
                })
            return {"events": events, "mouse_events": []}
            
    def _evaluate_detection(self, attack_type: str, payload: Dict, api_result: Dict) -> Dict:
        """Run offline detectors on the attack payload."""
        
        if attack_type == "bezier_bot":
            score = self.bezier_detector.detect(payload.get("mouse_events", []))
            return {"score": score, "method": "curvature_entropy"}
            
        elif attack_type == "keygan_synthetic":
            score = self.keygan_detector.detect(payload.get("events", []))
            return {"score": score, "method": "higher_order_stats"}
            
        elif attack_type == "stealth_puppeteer":
            score = self.stealth_detector.detect(
                payload.get("mouse_events", []),
                payload.get("events", [])
            )
            return {"score": score, "method": "behavioral_artifacts"}
            
        elif attack_type == "rdp_session":
            mouse_score = self.rdp_detector.detect_mouse(payload.get("mouse_events", []))
            key_score = self.rdp_detector.detect_keystrokes(payload.get("events", []))
            return {"score": max(mouse_score, key_score), "method": "rdp_artifacts"}
            
        elif "replay" in attack_type:
            score = self.replay_detector.detect(payload.get("events", []))
            return {"score": score, "method": "entropy_fingerprint"}
            
        return {"score": 0.0, "method": "none"}
        
    async def run_full_suite(self, target_user: str = "demo_user") -> Dict:
        """Run all attack types and produce summary report."""
        results = []
        for attack in self.ATTACK_TYPES:
            result = await self.run_attack(attack, target_user)
            results.append(result)
            
        blocked = sum(1 for r in results if r.get("blocked"))
        detected = sum(1 for r in results if r.get("detection_rate", 0) > 0.5)
        
        return {
            "total_attacks": len(self.ATTACK_TYPES),
            "blocked_by_api": blocked,
            "detected_by_offline": detected,
            "block_rate": blocked / len(self.ATTACK_TYPES),
            "detection_rate": detected / len(self.ATTACK_TYPES),
            "results": results
        }
