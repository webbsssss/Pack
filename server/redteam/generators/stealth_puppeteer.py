import numpy as np
from typing import List

class StealthPuppeteerDetector:
    def detect(self, mouse_events: List[dict], keystroke_events: List[dict]) -> float:
        """Returns automation probability [0, 1]."""
        signals = []
        if mouse_events:
            idle_variance = self._idle_micro_variance(mouse_events)
            if idle_variance < 0.1:
                signals.append(1.0)
            else:
                signals.append(0.0)
        else:
            signals.append(0.5)
        if len(mouse_events) > 5:
            velocities = []
            for i in range(1, len(mouse_events)):
                dx = mouse_events[i]["x"] - mouse_events[i-1]["x"]
                dy = mouse_events[i]["y"] - mouse_events[i-1]["y"]
                dt = mouse_events[i]["timestamp"] - mouse_events[i-1]["timestamp"]
                if dt > 0:
                    v = np.sqrt(dx**2 + dy**2) / dt
                    velocities.append(v)
                    
            if velocities:
                cv = np.std(velocities) / (np.mean(velocities) + 1e-10)
                if cv < 0.1:
                    signals.append(1.0)
                elif cv > 0.3:
                    signals.append(0.0)
                else:
                    signals.append(0.5)
            else:
                signals.append(0.5)
        else:
            signals.append(0.5)
        if len(keystroke_events) > 5:
            dwells = [e["keyup_ms"] - e["keydown_ms"] for e in keystroke_events]
            if dwells:
                cv = np.std(dwells) / (np.mean(dwells) + 1e-10)
                if cv < 0.05:
                    signals.append(1.0)
                else:
                    signals.append(0.0)
            else:
                signals.append(0.5)
        else:
            signals.append(0.5)
            
        return np.mean(signals) if signals else 0.0
        
    def _idle_micro_variance(self, events: List[dict]) -> float:
        """Compute pixel variance during sub-pixel 'idle' periods."""
        if len(events) < 3:
            return 0.0
        idle_segments = []
        segment = []
        for evt in events:
            if not segment:
                segment.append(evt)
            else:
                last = segment[-1]
                dist = np.sqrt((evt["x"] - last["x"])**2 + (evt["y"] - last["y"])**2)
                if dist < 2.0:
                    segment.append(evt)
                else:
                    if len(segment) >= 3:
                        idle_segments.append(segment)
                    segment = [evt]
                    
        if not idle_segments:
            return 0.0
            
        variances = []
        for seg in idle_segments:
            xs = [e["x"] for e in seg]
            ys = [e["y"] for e in seg]
            variances.append(np.var(xs) + np.var(ys))
            
        return np.mean(variances)
