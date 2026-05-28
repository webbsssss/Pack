export interface RawKeystrokeEvent {
    key: string;
    code: string;
    keydownTime: number;
    keyupTime: number;
    targetElement: string;
}

export interface KeystrokeFeatures {
    dwell_ms: number;
    flight_ms: number;
    latency_ms: number;
    key: string;
    code: string;
    isErrorCorrection: boolean;
}

export class KeystrokeSensor {
    private events: RawKeystrokeEvent[] = [];
    private activeKeys: Map<string, number> = new Map();
    private listeners: Array<(events: KeystrokeFeatures[]) => void> = [];
    private isCapturing = false;

    constructor(private target?: HTMLElement) {}

    start(): void {
        if (this.isCapturing) return;
        this.isCapturing = true;

        const element = this.target || document;
        element.addEventListener("keydown", this.onKeyDown, true);
        element.addEventListener("keyup", this.onKeyUp, true);
    }

    stop(): void {
        this.isCapturing = false;
        const element = this.target || document;
        element.removeEventListener("keydown", this.onKeyDown, true);
        element.removeEventListener("keyup", this.onKeyUp, true);
    }

    private onKeyDown = (e: KeyboardEvent): void => {
        const now = performance.now();
        this.activeKeys.set(e.code, now);
    };

    private onKeyUp = (e: KeyboardEvent): void => {
        const now = performance.now();
        const keydownTime = this.activeKeys.get(e.code);
        if (keydownTime === undefined) return;

        const event: RawKeystrokeEvent = {
            key: e.key,
            code: e.code,
            keydownTime,
            keyupTime: now,
            targetElement: (e.target as HTMLElement)?.tagName || "unknown",
        };

        this.events.push(event);
        this.activeKeys.delete(e.code);

        // Extract features and notify listeners
        const features = this.extractFeatures();
        if (features.length > 0) {
            this.listeners.forEach((cb) => cb(features));
        }
    };

    private extractFeatures(): KeystrokeFeatures[] {
        if (this.events.length < 2) return [];

        const features: KeystrokeFeatures[] = [];

        for (let i = 0; i < this.events.length; i++) {
            const evt = this.events[i];
            const dwell = evt.keyupTime - evt.keydownTime;

            let flight = 0;
            let latency = 0;

            if (i > 0) {
                const prev = this.events[i - 1];
                flight = evt.keydownTime - prev.keyupTime;
                latency = evt.keydownTime - prev.keydownTime;
            }

            const isErrorCorrection = evt.key === "Backspace" || evt.key === "Delete";

            features.push({
                dwell_ms: Math.round(dwell * 100) / 100,
                flight_ms: Math.round(flight * 100) / 100,
                latency_ms: Math.round(latency * 100) / 100,
                key: evt.key,
                code: evt.code,
                isErrorCorrection,
            });
        }

        return features;
    }

    onFeatures(callback: (features: KeystrokeFeatures[]) => void): void {
        this.listeners.push(callback);
    }

    getEvents(): RawKeystrokeEvent[] {
        return [...this.events];
    }

    clear(): void {
        this.events = [];
        this.activeKeys.clear();
    }

    getBatchPayload(sessionId: string, userPseudonym: string): object {
        return {
            session_id: sessionId,
            user_pseudonym: userPseudonym,
            events: this.events.map((e) => ({
                key: e.key,
                code: e.code,
                keydown_ms: Math.round(e.keydownTime * 100) / 100,
                keyup_ms: Math.round(e.keyupTime * 100) / 100,
            })),
        };
    }
}
