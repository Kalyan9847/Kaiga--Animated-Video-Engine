import { getStroke } from 'perfect-freehand';
import { ProsodyFrameCurveV3, SceneBeatV3 } from '../types_v3';
import { seededNoise } from '../../styles/StyleBible';

export interface ProsodySample {
  rms: number;
  pitch: number;
  onset: number;
  isPause: boolean;
  emphasisPulse: number;
}

export function useProsodySample(
  curve: ProsodyFrameCurveV3 | undefined,
  absFrame: number,
  fps = 30,
): ProsodySample {
  if (!curve || !curve.rms || curve.rms.length === 0) {
    return { rms: 0.35, pitch: 0.5, onset: 0, isPause: false, emphasisPulse: 0 };
  }
  const idx = Math.max(0, Math.min(curve.rms.length - 1, Math.round(absFrame)));
  const rms = curve.rms[idx] ?? 0.3;
  const pitch = curve.pitch_norm?.[idx] ?? 0.5;
  const onset = curve.onset?.[idx] ?? 0;
  const isPause = Boolean(curve.is_pause?.[idx]);

  // Smooth 10-frame decay pulse around emphasis peaks
  let emphasisPulse = 0;
  const emph = curve.emphasis_frames || [];
  for (let i = 0; i < emph.length; i++) {
    const dt = absFrame - emph[i];
    if (dt >= 0 && dt < Math.round(fps * 0.35)) {
      emphasisPulse = Math.max(emphasisPulse, 1 - dt / Math.round(fps * 0.35));
    }
  }
  return { rms, pitch, onset, isPause, emphasisPulse };
}

export function onTwosFrame(frame: number, fps = 30): number {
  const step = Math.max(1, Math.round(fps / 12));
  return Math.floor(frame / step) * step;
}

export function inkJitter(seed: number, amp = 1.4): number {
  return (seededNoise(seed) - 0.5) * 2 * amp;
}

/**
 * Converts a polyline into a crisp variable-width hand-inked manga brush SVG path via perfect-freehand.
 */
export function buildInkBrushPath(
  points: [number, number][],
  strokeWidth = 7,
  thinning = 0.45,
): string {
  if (points.length < 2) return '';
  const stroke = getStroke(points, {
    size: strokeWidth,
    thinning,
    smoothing: 0.55,
    streamline: 0.48,
    simulatePressure: true,
  });
  if (!stroke.length) return '';
  const d: string[] = [`M ${stroke[0][0].toFixed(1)} ${stroke[0][1].toFixed(1)}`];
  for (let i = 1; i < stroke.length; i++) {
    const [x0, y0] = stroke[i - 1];
    const [x1, y1] = stroke[i];
    const mx = ((x0 + x1) * 0.5).toFixed(1);
    const my = ((y0 + y1) * 0.5).toFixed(1);
    d.push(`Q ${x0.toFixed(1)} ${y0.toFixed(1)} ${mx} ${my}`);
  }
  d.push('Z');
  return d.join(' ');
}

/**
 * Generates deterministic multiplane camera transforms for continuous living papercraft motion.
 */
export function computeCameraTransform(
  move: SceneBeatV3['camera_move'],
  localFrame: number,
  durationFrames: number,
  prosody: ProsodySample,
): { scale: number; tx: number; ty: number; rotDeg: number } {
  const t = Math.max(0, Math.min(1, localFrame / Math.max(1, durationFrames)));
  const breathe = Math.sin(localFrame * 0.055) * 0.006;
  const tensionDamp = prosody.isPause ? 0.35 : 1.0;

  let scale = 1.0 + breathe;
  let tx = 0;
  let ty = 0;
  let rotDeg = 0;

  if (move === 'multiplane_push') {
    scale = 1.0 + 0.065 * t * tensionDamp + breathe;
    ty = -8 * t;
  } else if (move === 'multiplane_pull') {
    scale = 1.07 - 0.065 * t + breathe;
    ty = 6 * (1 - t);
  } else if (move === 'pan_left_to_right') {
    scale = 1.045;
    tx = (0.5 - t) * 34;
  } else if (move === 'pan_right_to_left') {
    scale = 1.045;
    tx = (t - 0.5) * 34;
  } else if (move === 'dutch_tension') {
    scale = 1.04 + 0.04 * t;
    rotDeg = -1.6 + 2.4 * t + prosody.emphasisPulse * 0.6;
  } else if (move === 'orbit_diorama') {
    scale = 1.03 + Math.sin(t * Math.PI) * 0.03;
    tx = Math.sin(t * Math.PI * 2) * 14;
    ty = Math.cos(t * Math.PI * 2) * 8;
  } else {
    scale = 1.01 + breathe;
  }
  return { scale, tx, ty, rotDeg };
}
