import * as THREE from 'three';
import { KAMISHIBAI_STYLE, seededNoise } from '../styles/StyleBible';

let cachedGrainCanvas: HTMLCanvasElement | null = null;

/**
 * Generates a tileable archival kozo-paper fiber grain canvas (cached once).
 */
export function getPaperGrainCanvas(size = 256): HTMLCanvasElement {
  if (cachedGrainCanvas) return cachedGrainCanvas;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;
  const img = ctx.createImageData(size, size);
  const d = img.data;

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = (y * size + x) * 4;
      const n1 = seededNoise(x * 0.7 + y * 13.1);
      const n2 = seededNoise(x * 3.1 - y * 1.9);
      const fiber = Math.sin(x * 0.14 + n1 * 2.5) * 0.5 + Math.cos(y * 0.17 + n2 * 2.2) * 0.5;
      const speck = n1 > 0.965 ? -26 : n2 < 0.03 ? 16 : 0;
      const val = Math.max(0, Math.min(255, Math.round(238 + fiber * 8 + speck)));
      d[idx] = val;
      d[idx + 1] = Math.max(0, val - 3);
      d[idx + 2] = Math.max(0, val - 9);
      d[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  cachedGrainCanvas = canvas;
  return canvas;
}

/**
 * Wraps an already-drawn foreground image/canvas with Style A's signature
 * Neo-Kamishibai cut-paper finish:
 *  1) Cardboard thickness edge (#C9C0AE) shifted (+offsetX, +offsetY)
 *  2) Die-cut off-white paper rim (#FCFBF7) dilated around alpha silhouette
 *  3) Crisp foreground artwork + subtle source-atop kozo paper fiber grain
 */
export function applyPaperCutFinish(
  sourceCanvas: HTMLCanvasElement,
  borderPx = KAMISHIBAI_STYLE.cutoutBorderPx,
  edgeOffset: [number, number] = KAMISHIBAI_STYLE.cardboardOffsetPx
): HTMLCanvasElement {
  const w = sourceCanvas.width;
  const h = sourceCanvas.height;

  const out = document.createElement('canvas');
  out.width = w;
  out.height = h;
  const ctx = out.getContext('2d')!;

  // Helper offscreen mask for tinted silhouette stamping
  const sil = document.createElement('canvas');
  sil.width = w;
  sil.height = h;
  const sCtx = sil.getContext('2d')!;

  const drawDilation = (color: string, ox: number, oy: number, radius: number) => {
    sCtx.clearRect(0, 0, w, h);
    sCtx.globalCompositeOperation = 'source-over';
    sCtx.drawImage(sourceCanvas, 0, 0);
    sCtx.globalCompositeOperation = 'source-in';
    sCtx.fillStyle = color;
    sCtx.fillRect(0, 0, w, h);

    const steps = 16;
    for (let i = 0; i < steps; i++) {
      const a = (i / steps) * Math.PI * 2;
      ctx.drawImage(sil, ox + Math.cos(a) * radius, oy + Math.sin(a) * radius);
    }
    if (radius > 6) {
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2;
        ctx.drawImage(sil, ox + Math.cos(a) * (radius * 0.5), oy + Math.sin(a) * (radius * 0.5));
      }
    }
    ctx.drawImage(sil, ox, oy);
  };

  // 1. Cardboard bevel thickness lip underneath
  drawDilation(KAMISHIBAI_STYLE.cardboardEdge, edgeOffset[0], edgeOffset[1], borderPx);

  // 2. Crisp off-white die-cut paper margin
  drawDilation(KAMISHIBAI_STYLE.paperRim, 0, 0, borderPx * 0.85);

  // 3. Draw crisp artwork on top
  ctx.drawImage(sourceCanvas, 0, 0);

  // 4. Subtle paper fiber grain masked strictly inside opaque pixels
  const grain = getPaperGrainCanvas();
  const pat = ctx.createPattern(grain, 'repeat');
  if (pat) {
    ctx.save();
    ctx.globalCompositeOperation = 'multiply';
    ctx.globalAlpha = 0.14;
    // Composite grain on temp canvas masked to cutout alpha so transparent holes stay 100% clear
    const gMask = document.createElement('canvas');
    gMask.width = w;
    gMask.height = h;
    const gCtx = gMask.getContext('2d')!;
    gCtx.drawImage(out, 0, 0);
    gCtx.globalCompositeOperation = 'source-in';
    gCtx.fillStyle = pat;
    gCtx.fillRect(0, 0, w, h);
    ctx.drawImage(gMask, 0, 0);
    ctx.restore();
  }

  return out;
}

/**
 * Configures crisp non-mipmapped Three.js CanvasTexture & matching alpha-cutout shadow material
 * so 2D cut-paper planes cast accurate silhouette shadows in 3D space.
 */
export function makeCrispCutoutTexture(canvas: HTMLCanvasElement): {
  texture: THREE.CanvasTexture;
  depthMaterial: THREE.MeshDepthMaterial;
} {
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  texture.needsUpdate = true;

  const depthMaterial = new THREE.MeshDepthMaterial({
    depthPacking: THREE.RGBADepthPacking,
    map: texture,
    alphaTest: 0.45,
  });

  return { texture, depthMaterial };
}

/**
 * Loads an SVG string onto a super-sampled HTMLCanvasElement safely via Image + Blob URL.
 */
export function rasterizeSvgString(
  svgString: string,
  width: number,
  height: number
): Promise<HTMLCanvasElement> {
  return new Promise((resolve, reject) => {
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      reject(new Error('2D context unavailable'));
      return;
    }
    const blob = new Blob([svgString], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      ctx.clearRect(0, 0, width, height);
      ctx.drawImage(img, 0, 0, width, height);
      URL.revokeObjectURL(url);
      resolve(canvas);
    };
    img.onerror = (err) => {
      URL.revokeObjectURL(url);
      reject(err instanceof Error ? err : new Error('Failed to rasterize SVG'));
    };
    img.src = url;
  });
}
