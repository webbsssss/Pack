use crate::KeystrokeEvent;
use crate::KeystrokeFeatures;
use std::collections::HashMap;

pub fn extract_keystroke_features(events: &[KeystrokeEvent]) -> Vec<KeystrokeFeatures> {
    let mut features = Vec::with_capacity(events.len());
    let mut error_count = 0usize;
    let total_keystrokes = events.len();

    for (i, event) in events.iter().enumerate() {
        let dwell = event.keyup_ms - event.keydown_ms;

        let (flight, latency) = if i > 0 {
            let prev = &events[i - 1];
            (
                event.keydown_ms - prev.keyup_ms,
                event.keydown_ms - prev.keydown_ms,
            )
        } else {
            (0.0, 0.0)
        };

        let digraph = if i > 0 {
            Some(latency)
        } else {
            None
        };

        let trigraph = if i > 1 {
            Some(event.keydown_ms - events[i - 2].keydown_ms)
        } else {
            None
        };

        let is_error_correction = event.key == "Backspace" || event.key == "Delete";
        if is_error_correction {
            error_count += 1;
        }

        features.push(KeystrokeFeatures {
            dwell_ms: (dwell * 100.0).round() / 100.0,
            flight_ms: (flight * 100.0).round() / 100.0,
            latency_ms: (latency * 100.0).round() / 100.0,
            key: event.key.clone(),
            code: event.code.clone(),
            is_error_correction,
            digraph_latency_ms: digraph,
            trigraph_latency_ms: trigraph,
            wpm: 0.0,
            error_rate: 0.0,
        });
    }

    // Session-level stats
    if total_keystrokes > 1 {
        let total_chars = total_keystrokes.saturating_sub(error_count);
        let first = events.first().unwrap().keydown_ms;
        let last = events.last().unwrap().keydown_ms;
        let total_time_min = (last - first) / 60000.0;
        let wpm = if total_time_min > 0.0 {
            (total_chars as f64 / 5.0) / total_time_min
        } else {
            0.0
        };
        let error_rate = error_count as f64 / total_keystrokes as f64;

        for f in features.iter_mut() {
            f.wpm = (wpm * 100.0).round() / 100.0;
            f.error_rate = (error_rate * 1000.0).round() / 1000.0;
        }
    }

    features
}

pub fn compute_session_entropy(latencies: &[f64]) -> f64 {
    if latencies.is_empty() {
        return 0.0;
    }
    let sum: f64 = latencies.iter().sum();
    if sum <= 0.0 {
        return 0.0;
    }
    let mut entropy = 0.0;
    for v in latencies {
        if *v > 0.0 {
            let p = v / sum;
            entropy -= p * p.log2();
        }
    }
    entropy
}
