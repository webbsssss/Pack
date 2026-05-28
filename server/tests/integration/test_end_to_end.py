import pytest
import httpx
import json

BASE_URL = "http://localhost:8080/v1"

@pytest.mark.asyncio
async def test_health():
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{BASE_URL}/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_enroll_and_verify():
    async with httpx.AsyncClient() as client:
        # Enroll
        enroll_payload = {
            "user_pseudonym": "e2e_test_user",
            "tenant_id": "default",
            "calibration_events": [
                {"key":"t","code":"KeyT","keydown_ms":0.0,"keyup_ms":100.0},
                {"key":"h","code":"KeyH","keydown_ms":150.0,"keyup_ms":220.0},
                {"key":"e","code":"KeyE","keydown_ms":280.0,"keyup_ms":350.0},
                {"key":" ","code":"Space","keydown_ms":400.0,"keyup_ms":450.0},
                {"key":"q","code":"KeyQ","keydown_ms":500.0,"keyup_ms":580.0},
                {"key":"u","code":"KeyU","keydown_ms":620.0,"keyup_ms":690.0},
                {"key":"i","code":"KeyI","keydown_ms":740.0,"keyup_ms":810.0},
                {"key":"c","code":"KeyC","keydown_ms":850.0,"keyup_ms":920.0},
                {"key":"k","code":"KeyK","keydown_ms":960.0,"keyup_ms":1030.0},
                {"key":" ","code":"Space","keydown_ms":1080.0,"keyup_ms":1130.0},
                {"key":"b","code":"KeyB","keydown_ms":1180.0,"keyup_ms":1250.0},
                {"key":"r","code":"KeyR","keydown_ms":1300.0,"keyup_ms":1380.0},
                {"key":"o","code":"KeyO","keydown_ms":1420.0,"keyup_ms":1490.0},
                {"key":"w","code":"KeyW","keydown_ms":1540.0,"keyup_ms":1610.0},
                {"key":"n","code":"KeyN","keydown_ms":1660.0,"keyup_ms":1730.0},
            ]
        }
        resp = await client.post(f"{BASE_URL}/enroll", json=enroll_payload)
        assert resp.status_code == 200
        assert resp.json()["status"] == "active"
        
        # Verify
        verify_payload = {
            "user_pseudonym": "e2e_test_user",
            "events": [
                {"key":"t","code":"KeyT","keydown_ms":0.0,"keyup_ms":105.0},
                {"key":"h","code":"KeyH","keydown_ms":155.0,"keyup_ms":225.0},
                {"key":"e","code":"KeyE","keydown_ms":285.0,"keyup_ms":355.0},
                {"key":" ","code":"Space","keydown_ms":405.0,"keyup_ms":455.0},
                {"key":"q","code":"KeyQ","keydown_ms":505.0,"keyup_ms":585.0},
                {"key":"u","code":"KeyU","keydown_ms":625.0,"keyup_ms":695.0},
                {"key":"i","code":"KeyI","keydown_ms":745.0,"keyup_ms":815.0},
                {"key":"c","code":"KeyC","keydown_ms":855.0,"keyup_ms":925.0},
                {"key":"k","code":"KeyK","keydown_ms":965.0,"keyup_ms":1035.0},
                {"key":" ","code":"Space","keydown_ms":1085.0,"keyup_ms":1135.0},
            ],
            "mouse_events": [
                {"x":100,"y":200,"timestamp":0.0},
                {"x":150,"y":210,"timestamp":50.0},
                {"x":200,"y":220,"timestamp":100.0},
            ]
        }
        resp = await client.post(f"{BASE_URL}/verify", json=verify_payload)
        assert resp.status_code == 200
        data = resp.json()
        assert "risk_score" in data
        assert "p_value" in data
        assert "conformal_guarantee" in data
        assert data["decision"] == "PASS"
