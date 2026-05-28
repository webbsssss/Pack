// Placeholder for mouse trajectory feature extraction

#[derive(Clone)]
pub struct MouseEvent {
    pub x: f64,
    pub y: f64,
    pub timestamp_ms: f64,
}

pub struct MouseFeatures {
    pub velocity_magnitude: f64,
    pub acceleration_magnitude: f64,
    pub curvature: f64,
}

pub fn extract_mouse_features(_events: &[MouseEvent]) -> Vec<MouseFeatures> {
    vec![]
}
