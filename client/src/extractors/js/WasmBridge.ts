import type { KeystrokeFeatures } from "../../sensors/KeystrokeSensor";

let wasmModule: any = null;

export async function loadWasm(): Promise<void> {
    if (wasmModule) return;
    // Load the compiled WASM module
    // Path assumes wasm-pack output in pkg/ directory
    const mod = await import("../wasm/pkg/behavioral_extractor.js");
    wasmModule = mod;
}

export function extractKeystrokeFeaturesWasm(events: Array<{
    key: string;
    code: string;
    keydown_ms: number;
    keyup_ms: number;
}>): KeystrokeFeatures[] {
    if (!wasmModule) {
        throw new Error("WASM module not loaded. Call loadWasm() first.");
    }
    const json = JSON.stringify(events);
    const resultJson = wasmModule.extract_keystroke_features_js(json);
    return JSON.parse(resultJson) as KeystrokeFeatures[];
}

export function applyLocalDpWasm(features: number[][], epsilon: number = 1.0): number[][] {
    if (!wasmModule) {
        throw new Error("WASM module not loaded. Call loadWasm() first.");
    }
    const json = JSON.stringify(features);
    const resultJson = wasmModule.apply_local_dp_js(json, epsilon);
    return JSON.parse(resultJson);
}

export function computeEntropyWasm(values: number[]): number {
    if (!wasmModule) {
        throw new Error("WASM module not loaded. Call loadWasm() first.");
    }
    const json = JSON.stringify(values);
    return wasmModule.compute_entropy_js(json);
}
