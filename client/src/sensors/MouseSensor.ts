export interface RawMouseEvent {
    x: number;
    y: number;
    timestamp: number;
    type: "move" | "click" | "drag" | "scroll";
    button?: number;
    targetElement: string;
}

export interface MouseFeatures {
    vx: number;
    vy: number;
    v_mag: number;
    ax: number;
    ay: number;
    a_mag: number;
    jerk_mag: number;
    curvature: number;
    angular_velocity: number;
    straightness_index: number;
}

export class MouseSensor {
    private events: RawMouseEvent[] = [];
    private isCapturing = false;
    private lastMoveTime = 0;
    private listeners: Array<(events: MouseFeatures[]) => void> = [];

    constructor(private target?: HTMLElement) {}

    start(): void {
        if (this.isCapturing) return;
        this.isCapturing = true;
        const el = this.target || document;
        el.addEventListener("mousemove", this.onMouseMove, true);
        el.addEventListener("mousedown", this.onMouseDown, true);
        el.addEventListener("mouseup", this.onMouseUp, true);
    }

    stop(): void {
        this.isCapturing = false;
        const el = this.target || document;
        el.removeEventListener("mousemove", this.onMouseMove, true);
        el.removeEventListener("mousedown", this.onMouseDown, true);
        el.removeEventListener("mouseup", this.onMouseUp, true);
    }

    private onMouseMove = (e: Event): void => {
        const me = e as MouseEvent;
        const now = performance.now();
        // Throttle to ~60Hz minimum (don't capture faster than 16ms)
        if (now - this.lastMoveTime < 8) return;
        this.lastMoveTime = now;

        this.events.push({
            x: me.clientX,
            y: me.clientY,
            timestamp: now,
            type: "move",
            targetElement: (me.target as HTMLElement)?.tagName || "unknown",
        });

        if (this.events.length > 2) {
            const features = this.extractFeatures();
            if (features.length > 0) {
                this.listeners.forEach((cb) => cb(features));
            }
        }
    };

    private onMouseDown = (e: Event): void => {
        const me = e as MouseEvent;
        this.events.push({
            x: me.clientX,
            y: me.clientY,
            timestamp: performance.now(),
            type: "click",
            button: me.button,
            targetElement: (me.target as HTMLElement)?.tagName || "unknown",
        });
    };

    private onMouseUp = (e: Event): void => {
        const me = e as MouseEvent;
        this.events.push({
            x: me.clientX,
            y: me.clientY,
            timestamp: performance.now(),
            type: "drag",
            button: me.button,
            targetElement: (me.target as HTMLElement)?.tagName || "unknown",
        });
    };

    private extractFeatures(): MouseFeatures[] {
        if (this.events.length < 3) return [];
        const features: MouseFeatures[] = [];

        for (let i = 2; i < this.events.length; i++) {
            const e0 = this.events[i - 2];
            const e1 = this.events[i - 1];
            const e2 = this.events[i];

            const dt1 = e1.timestamp - e0.timestamp;
            const dt2 = e2.timestamp - e1.timestamp;
            if (dt1 <= 0 || dt2 <= 0) continue;

            const dx1 = e1.x - e0.x;
            const dy1 = e1.y - e0.y;
            const dx2 = e2.x - e1.x;
            const dy2 = e2.y - e1.y;

            const vx1 = dx1 / dt1;
            const vy1 = dy1 / dt1;
            const v_mag1 = Math.sqrt(vx1 * vx1 + vy1 * vy1);

            const vx2 = dx2 / dt2;
            const vy2 = dy2 / dt2;
            const ax = (vx2 - vx1) / dt2;
            const ay = (vy2 - vy1) / dt2;
            const a_mag = Math.sqrt(ax * ax + ay * ay);

            const jerk_mag = a_mag; // Simplified

            // Curvature: |v × a| / |v|³
            const cross = vx2 * ay - vy2 * ax;
            const v_mag2 = Math.sqrt(vx2 * vx2 + vy2 * vy2);
            const curvature = v_mag2 > 0.001 ? Math.abs(cross) / (v_mag2 ** 3) : 0;

            // Angular velocity
            const theta1 = Math.atan2(dy1, dx1);
            const theta2 = Math.atan2(dy2, dx2);
            const angular_vel = Math.abs(theta2 - theta1) / dt2;

            // Straightness index (5-point window)
            let straightness = 1.0;
            if (i >= 4) {
                const start = this.events[i - 4];
                const end = e2;
                const euclidean = Math.sqrt((end.x - start.x) ** 2 + (end.y - start.y) ** 2);
                let pathLen = 0;
                for (let j = i - 3; j <= i; j++) {
                    pathLen += Math.sqrt(
                        (this.events[j].x - this.events[j - 1].x) ** 2 +
                        (this.events[j].y - this.events[j - 1].y) ** 2
                    );
                }
                straightness = pathLen > 0 ? euclidean / pathLen : 1.0;
            }

            features.push({
                vx: Math.round(vx2 * 100) / 100,
                vy: Math.round(vy2 * 100) / 100,
                v_mag: Math.round(v_mag2 * 100) / 100,
                ax: Math.round(ax * 100) / 100,
                ay: Math.round(ay * 100) / 100,
                a_mag: Math.round(a_mag * 100) / 100,
                jerk_mag: Math.round(jerk_mag * 100) / 100,
                curvature: Math.round(curvature * 10000) / 10000,
                angular_velocity: Math.round(angular_vel * 100) / 100,
                straightness_index: Math.round(straightness * 100) / 100,
            });
        }

        return features;
    }

    onFeatures(callback: (features: MouseFeatures[]) => void): void {
        this.listeners.push(callback);
    }

    getEvents(): RawMouseEvent[] {
        return [...this.events];
    }

    clear(): void {
        this.events = [];
        this.lastMoveTime = 0;
    }

    getBatchPayload(sessionId: string, userPseudonym: string): object {
        return {
            session_id: sessionId,
            user_pseudonym: userPseudonym,
            events: this.events.map((e) => ({
                x: e.x,
                y: e.y,
                timestamp: Math.round(e.timestamp * 100) / 100,
                type: e.type,
            })),
        };
    }
}
