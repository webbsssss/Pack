import { KeystrokeSensor } from "./sensors/KeystrokeSensor";
import { MouseSensor } from "./sensors/MouseSensor";

export { KeystrokeSensor, MouseSensor };
export type { KeystrokeFeatures, RawKeystrokeEvent } from "./sensors/KeystrokeSensor";
export type { MouseFeatures, RawMouseEvent } from "./sensors/MouseSensor";

// Demo: wire keystroke sensor to console
if (typeof window !== "undefined") {
    (window as any).KeystrokeSensor = KeystrokeSensor;
}
