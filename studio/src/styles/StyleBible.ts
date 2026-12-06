/**
 * Style A: Neo-Kamishibai "Paper-Cut Manga" (Locked Signature Style Bible)
 *
 * Visual DNA:
 *  - Warm archival kozo-paper backdrop (#F6F3EB / #EDE7D7) -- never digital pure white.
 *  - Charcoal-brown anime ink (#1B1620), flat 2-tone cel fills + crisp 1-step cool-slate shadow.
 *  - Die-cut off-white paper border (#FCFBF7) + subtle cardboard thickness edge (#CFC6B5).
 *  - Real 3D depth planes (Z = -5.5 wall, Z = -2.2 midground panels, Z = 0 hero, Z = +1.4 prop)
 *    with alpha-mapped directional cutout shadows and a single vibrant spot accent.
 *  - Neutral tone mapping (flat) so paper whites and spot colors stay 100% pure.
 */

export interface KamishibaiStyleTokens {
  slug: 'kamishibai_paper';
  paperBg: string;
  paperSecondary: string;
  paperRim: string;
  cardboardEdge: string;
  inkColor: string;
  celShadowCool: string;
  defaultAccent: string;
  blushPink: string;
  panelBorderPx: number;
  cutoutBorderPx: number;
  cardboardOffsetPx: [number, number];
  characterFps: 12;
  cameraFps: 24;
  depthPlanes: {
    backdropZ: number;
    midgroundZ: number;
    heroZ: number;
    foregroundPropZ: number;
  };
  lighting: {
    ambientIntensity: number;
    keyColor: string;
    keyIntensity: number;
    keyPosition: [number, number, number];
    fillColor: string;
    fillIntensity: number;
  };
  typography: {
    captionFamily: string;
    jpSfxFamily: string;
    displayFamily: string;
  };
}

export const KAMISHIBAI_STYLE: KamishibaiStyleTokens = {
  slug: 'kamishibai_paper',
  paperBg: '#F6F3EB',
  paperSecondary: '#EAE3D2',
  paperRim: '#FCFBF7',
  cardboardEdge: '#C9C0AE',
  inkColor: '#1B1620',
  celShadowCool: '#C6C3D4',
  defaultAccent: '#FF003C',
  blushPink: '#F48C9C',
  panelBorderPx: 7,
  cutoutBorderPx: 14,
  cardboardOffsetPx: [4, 6],
  characterFps: 12,
  cameraFps: 24,
  depthPlanes: {
    backdropZ: -5.4,
    midgroundZ: -2.1,
    heroZ: 0.0,
    foregroundPropZ: 1.55,
  },
  lighting: {
    ambientIntensity: 0.88,
    keyColor: '#FFF9EE',
    keyIntensity: 1.65,
    keyPosition: [2.8, 4.6, 5.2],
    fillColor: '#DCE2F2',
    fillIntensity: 0.55,
  },
  typography: {
    captionFamily: '"Arial Black", "Impact", "Segoe UI", sans-serif',
    jpSfxFamily: '"Yu Gothic", "Meiryo", "MS Gothic", sans-serif',
    displayFamily: '"Impact", "Arial Black", sans-serif',
  },
};

export function quantizeFrameOnTwos(frame: number, fps = 24): number {
  const step = Math.max(1, Math.round(fps / 12));
  return Math.floor(frame / step) * step;
}

export function seededNoise(seed: number): number {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}
