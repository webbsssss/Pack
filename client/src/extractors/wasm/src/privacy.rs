use rand::distributions::{Distribution, Laplace};
use rand::thread_rng;

pub fn add_laplace_noise(value: f64, epsilon: f64, sensitivity: f64) -> f64 {
    let scale = sensitivity / epsilon;
    let laplace = Laplace::new(0.0, scale).unwrap();
    let noise = laplace.sample(&mut thread_rng());
    value + noise
}

pub fn apply_local_dp(features: &mut [f64], epsilon: f64) {
    let sensitivity = 1.0;
    for v in features.iter_mut() {
        *v = add_laplace_noise(*v, epsilon, sensitivity);
    }
}

pub fn shannon_entropy(values: &[f64]) -> f64 {
    if values.is_empty() {
        return 0.0;
    }
    let sum: f64 = values.iter().sum();
    if sum <= 0.0 {
        return 0.0;
    }
    let mut entropy = 0.0;
    for v in values {
        if *v > 0.0 {
            let p = v / sum;
            entropy -= p * p.log2();
        }
    }
    entropy
}
