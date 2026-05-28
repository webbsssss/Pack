use wasm_bindgen::prelude::*;
use serde::{Deserialize, Serialize};

pub mod keystroke;
pub mod mouse;
pub mod privacy;

#[derive(Serialize, Deserialize, Clone)]
pub struct KeystrokeEvent {
    pub key: String,
    pub code: String,
    pub keydown_ms: f64,
    pub keyup_ms: f64,
}

#[derive(Serialize, Deserialize)]
pub struct KeystrokeFeatures {
    pub dwell_ms: f64,
    pub flight_ms: f64,
    pub latency_ms: f64,
    pub key: String,
    pub code: String,
    pub is_error_correction: bool,
    pub digraph_latency_ms: Option<f64>,
    pub trigraph_latency_ms: Option<f64>,
    pub wpm: f64,
    pub error_rate: f64,
}

#[wasm_bindgen]
pub fn extract_keystroke_features_js(events_json: &str) -> String {
    let events: Vec<KeystrokeEvent> = serde_json::from_str(events_json).unwrap_or_default();
    let features = keystroke::extract_keystroke_features(&events);
    serde_json::to_string(&features).unwrap_or_default()
}

#[wasm_bindgen]
pub fn apply_local_dp_js(features_json: &str, epsilon: f64) -> String {
    let mut features: Vec<Vec<f64>> = serde_json::from_str(features_json).unwrap_or_default();
    for vec in features.iter_mut() {
        privacy::apply_local_dp(vec, epsilon);
    }
    serde_json::to_string(&features).unwrap_or_default()
}

#[wasm_bindgen]
pub fn compute_entropy_js(values_json: &str) -> f64 {
    let values: Vec<f64> = serde_json::from_str(values_json).unwrap_or_default();
    privacy::shannon_entropy(&values)
}
