import React, { useEffect, useMemo } from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import * as THREE from 'three';
import {
  CharacterAction,
  CharacterPersona,
  EmotionV2,
  GestureV2,
  VisemeCode,
  VisemeSpan,
} from '../types';
import { makeCrispCutoutTexture } from '../utils/paperFinish';

interface Articulated25DRigProps {
  persona: CharacterPersona;
  action: CharacterAction;
  visemes?: VisemeSpan[];
  beatStartFrame: number;
  durationFrames: number;
  impactOffsetFrames: number;
  inkColor?: string;
  accentColor?: string;
  position?: [number, number, number];
  scale?: number;
}

type HandShape = 'open' | 'point' | 'fist' | 'thumbs' | 'pinch' | 'cup';

interface GestureAngles {
  shL: number;
  elL: number;
  shR: number;
  elR: number;
  handL: HandShape;
  handR: HandShape;
  torsoZ: number;
  headZ: number;
  liftL: number;
  liftR: number;
  slumpY: number;
}

const GESTURE_TARGETS: Record<GestureV2, GestureAngles> = {
  relaxed_idle: { shL: -0.14, elL: 0.22, shR: 0.14, elR: -0.22, handL: 'open', handR: 'open', torsoZ: 0, headZ: 0, liftL: 0, liftR: 0, slumpY: 0 },
  wave_hi: { shL: -0.18, elL: 0.25, shR: 2.15, elR: 0.72, handL: 'open', handR: 'open', torsoZ: -0.04, headZ: 0.06, liftL: 0, liftR: 0.04, slumpY: 0.02 },
  point_prop: { shL: -0.18, elL: 0.32, shR: 0.78, elR: 1.05, handL: 'open', handR: 'point', torsoZ: -0.04, headZ: -0.04, liftL: 0, liftR: 0.02, slumpY: 0 },
  shrug_confused: { shL: -0.78, elL: -1.18, shR: 0.78, elR: 1.18, handL: 'open', handR: 'open', torsoZ: 0, headZ: 0.10, liftL: 0.05, liftR: 0.05, slumpY: -0.02 },
  palm_present: { shL: -0.20, elL: 0.38, shR: 0.62, elR: 1.12, handL: 'open', handR: 'open', torsoZ: -0.02, headZ: 0.03, liftL: 0, liftR: 0.02, slumpY: 0 },
  think_chin: { shL: -0.22, elL: 0.48, shR: 0.65, elR: 1.85, handL: 'open', handR: 'pinch', torsoZ: 0.03, headZ: 0.08, liftL: 0, liftR: 0.02, slumpY: 0 },
  hands_up_shock: { shL: -1.85, elL: -0.90, shR: 1.85, elR: 0.90, handL: 'open', handR: 'open', torsoZ: 0, headZ: -0.03, liftL: 0.06, liftR: 0.06, slumpY: 0.04 },
  arms_crossed: { shL: 0.46, elL: -1.45, shR: -0.46, elR: 1.45, handL: 'fist', handR: 'fist', torsoZ: 0, headZ: -0.04, liftL: 0.01, liftR: 0.01, slumpY: 0 },
  count_fingers: { shL: -0.20, elL: 0.40, shR: 0.88, elR: 1.18, handL: 'open', handR: 'pinch', torsoZ: -0.02, headZ: 0.04, liftL: 0, liftR: 0.03, slumpY: 0 },
  thumbs_up: { shL: -0.18, elL: 0.35, shR: 0.96, elR: 1.08, handL: 'open', handR: 'thumbs', torsoZ: -0.03, headZ: 0.05, liftL: 0, liftR: 0.03, slumpY: 0.02 },
  slump_tired: { shL: -0.10, elL: 0.12, shR: 0.10, elR: -0.12, handL: 'open', handR: 'open', torsoZ: 0.05, headZ: -0.12, liftL: -0.03, liftR: -0.03, slumpY: -0.07 },
  sip_cup: { shL: -0.18, elL: 0.25, shR: 0.78, elR: 1.55, handL: 'open', handR: 'cup', torsoZ: 0.02, headZ: -0.05, liftL: 0, liftR: 0.03, slumpY: 0 },
};

function shadeHex(hex: string, factor: number): string {
  const clean = hex.replace('#', '');
  const n = parseInt(clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean, 16);
  const r = Math.max(0, Math.min(255, Math.round(((n >> 16) & 255) * factor)));
  const g = Math.max(0, Math.min(255, Math.round(((n >> 8) & 255) * factor)));
  const b = Math.max(0, Math.min(255, Math.round((n & 255) * factor)));
  return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
}

function drawPath(
  ctx: CanvasRenderingContext2D,
  d: string,
  fill: string | CanvasGradient | null,
  stroke: string | null,
  lw = 5.0,
  alpha = 1.0
): void {
  const p = new Path2D(d);
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill(p);
  }
  if (stroke && lw > 0) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    ctx.stroke(p);
  }
  ctx.restore();
}

function makeCanvasTex(w: number, h: number, paint: (ctx: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;
  paint(ctx);
  return makeCrispCutoutTexture(canvas);
}

function paintTorsoCanvas(ctx: CanvasRenderingContext2D, p: CharacterPersona, ink: string, accent: string): void {
  const topS = shadeHex(p.outfit_top_hex, 0.78);
  const botS = shadeHex(p.outfit_bottom_hex, 0.78);
  const skinS = shadeHex(p.skin_hex, 0.85);
  const widthMul = p.body_build === 'broad' ? 1.12 : p.body_build === 'slim' ? 0.90 : p.body_build === 'compact' ? 0.95 : 1.0;

  ctx.save();
  ctx.translate(220, 260);
  ctx.scale(widthMul, 1.0);
  ctx.translate(-220, -260);

  // Lower trousers/skirt
  drawPath(ctx, 'M 136 330 L 304 330 L 322 505 L 234 505 L 224 415 L 216 415 L 206 505 L 118 505 Z', p.outfit_bottom_hex, ink, 5.2);
  drawPath(ctx, 'M 136 330 L 176 330 L 166 505 L 118 505 Z', botS, null, 0, 0.55);

  // Neck + collar shadow
  drawPath(ctx, 'M 192 52 L 248 52 L 254 128 L 186 128 Z', p.skin_hex, ink, 5.0);
  drawPath(ctx, 'M 192 66 Q 220 96 248 66 L 250 96 Q 220 112 190 96 Z', skinS, null, 0);

  // Outfit silhouettes (9 distinct garments)
  if (p.outfit_style === 'blazer') {
    drawPath(ctx, 'M 144 114 L 296 114 L 310 335 L 130 335 Z', '#FBF9F4', ink, 5.0);
    drawPath(ctx, 'M 220 120 L 208 164 L 220 264 L 232 164 Z', accent, ink, 4.0);
    drawPath(ctx, 'M 122 146 C 124 114, 152 108, 194 110 L 204 335 L 112 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 318 146 C 316 114, 288 108, 246 110 L 236 335 L 328 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 194 112 L 154 142 L 196 232 Z', topS, ink, 4.0);
    drawPath(ctx, 'M 246 112 L 286 142 L 244 232 Z', topS, ink, 4.0);
  } else if (p.outfit_style === 'lab_coat') {
    drawPath(ctx, 'M 144 114 L 296 114 L 308 335 L 132 335 Z', accent, ink, 5.0);
    drawPath(ctx, 'M 118 146 C 120 114, 150 108, 196 110 L 206 435 L 106 435 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 322 146 C 320 114, 290 108, 244 110 L 234 435 L 334 435 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 196 112 L 154 148 L 196 230 Z', topS, ink, 4.0);
    drawPath(ctx, 'M 244 112 L 286 148 L 244 230 Z', topS, ink, 4.0);
    // Pocket & pen
    drawPath(ctx, 'M 254 226 L 298 226 L 298 272 L 254 272 Z', topS, ink, 3.6);
  } else if (p.outfit_style === 'trenchcoat') {
    drawPath(ctx, 'M 120 148 C 122 114, 154 108, 220 108 C 286 108, 318 114, 320 148 L 342 440 L 98 440 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 122 134 L 176 112 L 160 440 L 98 440 Z', topS, null, 0, 0.52);
    drawPath(ctx, 'M 184 112 L 220 162 L 160 184 Z', topS, ink, 4.2);
    drawPath(ctx, 'M 256 112 L 220 162 L 280 184 Z', topS, ink, 4.2);
    drawPath(ctx, 'M 118 250 L 322 250 L 322 270 L 118 270 Z', accent, ink, 4.0);
  } else if (p.outfit_style === 'apron') {
    drawPath(ctx, 'M 122 148 C 122 114, 152 108, 190 108 L 250 108 C 288 108, 318 114, 318 148 L 314 335 L 126 335 Z', '#F5EFE6', ink, 5.2);
    drawPath(ctx, 'M 150 156 L 290 156 L 304 405 L 136 405 Z', p.outfit_top_hex, ink, 5.0);
    drawPath(ctx, 'M 164 116 L 168 158 M 276 116 L 272 158', null, p.outfit_top_hex, 8.0);
    drawPath(ctx, 'M 172 256 L 268 256 L 272 318 L 168 318 Z', topS, ink, 3.8);
  } else if (p.outfit_style === 'jacket') {
    drawPath(ctx, 'M 148 114 L 292 114 L 304 335 L 136 335 Z', '#F8FAFC', ink, 4.8);
    drawPath(ctx, 'M 122 146 C 124 114, 152 108, 194 110 L 198 335 L 116 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 318 146 C 316 114, 288 108, 246 110 L 242 335 L 324 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 192 112 L 160 150 L 192 200 Z', topS, ink, 4.0);
    drawPath(ctx, 'M 248 112 L 280 150 L 248 200 Z', topS, ink, 4.0);
  } else if (p.outfit_style === 'sweater') {
    drawPath(ctx, 'M 122 148 C 122 114, 152 108, 192 108 L 248 108 C 288 108, 318 114, 318 148 L 314 335 L 126 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 180 108 Q 220 144 260 108 Q 248 130 220 134 Q 192 130 180 108 Z', topS, ink, 4.2);
    drawPath(ctx, 'M 126 310 L 314 310 L 314 335 L 126 335 Z', topS, ink, 4.0);
  } else if (p.outfit_style === 'turtleneck') {
    drawPath(ctx, 'M 184 86 Q 220 96 256 86 L 260 120 L 180 120 Z', topS, ink, 4.8);
    drawPath(ctx, 'M 124 148 C 124 116, 154 110, 190 110 L 250 110 C 286 110, 316 116, 316 148 L 312 335 L 128 335 Z', p.outfit_top_hex, ink, 5.2);
  } else if (p.outfit_style === 'tshirt') {
    drawPath(ctx, 'M 124 148 C 124 116, 154 110, 190 110 L 250 110 C 286 110, 316 116, 316 148 L 312 335 L 128 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 178 112 Q 220 146 262 112', null, accent, 7.0);
  } else {
    // Hoodie
    drawPath(ctx, 'M 122 148 C 122 116, 152 110, 188 110 L 252 110 C 288 110, 318 116, 318 148 L 314 335 L 126 335 Z', p.outfit_top_hex, ink, 5.2);
    drawPath(ctx, 'M 162 108 Q 220 146 278 108 Q 288 134 260 148 Q 220 162 180 148 Q 152 134 162 108 Z', topS, ink, 4.6);
    drawPath(ctx, 'M 156 232 L 284 232 L 296 314 L 144 314 Z', topS, ink, 4.0);
    drawPath(ctx, 'M 198 148 L 194 214 M 242 148 L 246 214', null, accent, 5.5);
  }

  // Optional chest/neck accessories
  if (p.accessory === 'bowtie') {
    drawPath(ctx, 'M 220 122 L 194 108 L 194 136 Z M 220 122 L 246 108 L 246 136 Z', accent, ink, 3.6);
  } else if (p.accessory === 'stethoscope') {
    drawPath(ctx, 'M 180 112 Q 174 188 220 198 Q 266 188 260 112', null, '#334155', 6.5);
    drawPath(ctx, 'M 220 198 L 220 228', null, '#334155', 5.0);
  }

  ctx.restore();
}

function paintHeadAndHairCanvas(ctx: CanvasRenderingContext2D, p: CharacterPersona, ink: string, accent: string, layer: 'back' | 'front'): void {
  const grad = ctx.createLinearGradient(0, 60, 0, 420);
  grad.addColorStop(0, p.hair_hex);
  grad.addColorStop(0.75, p.hair_hex);
  grad.addColorStop(1, p.hair_highlight_hex);
  const hairS = shadeHex(p.hair_hex, 0.78);
  const skinS = shadeHex(p.skin_hex, 0.86);

  if (layer === 'back') {
    if (p.hair_style === 'long_sweep') {
      drawPath(ctx, 'M 122 150 C 86 240, 88 385, 118 475 L 176 445 L 220 468 L 264 445 L 322 475 C 352 385, 354 240, 318 150 C 296 72, 144 72, 122 150 Z', grad, ink, 5.2);
    } else if (p.hair_style === 'wavy_bob') {
      drawPath(ctx, 'M 124 155 C 94 225, 102 318, 138 345 L 180 330 L 260 330 L 302 345 C 338 318, 346 225, 316 155 C 296 75, 144 75, 124 155 Z', grad, ink, 5.2);
    } else if (p.hair_style === 'high_ponytail') {
      drawPath(ctx, 'M 264 98 C 345 96, 382 195, 354 315 C 330 275, 326 225, 294 185 Z', grad, ink, 5.0);
      drawPath(ctx, 'M 134 155 C 138 78, 302 78, 306 155 L 300 265 L 140 265 Z', grad, ink, 5.0);
    } else if (p.hair_style === 'twin_buns') {
      ctx.fillStyle = p.hair_hex;
      ctx.strokeStyle = ink;
      ctx.lineWidth = 5.0;
      for (const bx of [130, 310]) {
        ctx.beginPath();
        ctx.arc(bx, 118, 38, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      drawPath(ctx, 'M 132 158 C 136 82, 304 82, 308 158 L 298 265 L 142 265 Z', grad, ink, 5.0);
    } else if (p.hair_style === 'afro_puff') {
      ctx.fillStyle = p.hair_hex;
      ctx.strokeStyle = ink;
      ctx.lineWidth = 5.2;
      for (const [cx, cy, r] of [[220, 122, 92], [148, 152, 62], [292, 152, 62], [170, 96, 54], [270, 96, 54]] as const) {
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fill();
      }
      drawPath(ctx, 'M 118 210 C 86 140, 140 44, 220 44 C 300 44, 354 140, 322 210 Z', null, ink, 5.2);
    } else if (p.hair_style !== 'bald_clean') {
      drawPath(ctx, 'M 132 162 C 134 80, 306 80, 308 162 L 296 250 L 144 250 Z', hairS, ink, 4.8);
    }
    return;
  }

  // Front layer: Ears + Face Base + Blush + Nose + Facial Hair + Front Hair + Accessories
  ctx.fillStyle = p.skin_hex;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 4.6;
  for (const ex of [130, 310]) {
    ctx.beginPath();
    ctx.ellipse(ex, 222, 14, 21, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (p.accessory === 'earrings') {
      ctx.fillStyle = accent;
      ctx.beginPath();
      ctx.arc(ex, 245, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = p.skin_hex;
    }
  }

  // Face contour per face_shape
  const facePath =
    p.face_shape === 'round'
      ? 'M 134 210 C 134 118, 306 118, 306 210 C 306 286, 276 322, 220 322 C 164 322, 134 286, 134 210 Z'
      : p.face_shape === 'square'
        ? 'M 136 200 C 136 120, 304 120, 304 200 L 298 286 Q 290 318 220 322 Q 150 318 142 286 Z'
        : p.face_shape === 'angular'
          ? 'M 138 198 C 138 122, 302 122, 302 198 L 288 272 L 220 324 L 152 272 Z'
          : 'M 136 200 C 134 120, 306 120, 304 200 C 304 265, 286 294, 256 314 C 235 325, 205 325, 184 314 C 154 294, 136 265, 136 200 Z';

  drawPath(ctx, facePath, p.skin_hex, ink, 5.2);
  drawPath(ctx, 'M 139 218 C 145 270, 162 296, 194 316 L 206 316 C 176 290, 162 260, 158 212 Z', skinS, null, 0, 0.52);

  // Subtle cheek warmth
  ctx.save();
  ctx.globalAlpha = 0.24;
  ctx.fillStyle = '#F48C9C';
  for (const bx of [172, 268]) {
    ctx.beginPath();
    ctx.ellipse(bx, 250, 18, 8, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Nose
  drawPath(ctx, 'M 220 232 L 216 245 L 223 247', null, ink, 3.2);

  // Facial hair
  if (p.facial_hair === 'stubble') {
    ctx.fillStyle = shadeHex(p.hair_hex, 0.9);
    ctx.globalAlpha = 0.22;
    drawPath(ctx, 'M 152 252 C 160 302, 188 320, 220 322 C 252 320, 280 302, 288 252 C 266 284, 174 284, 152 252 Z', ctx.fillStyle, null, 0, 0.28);
    ctx.globalAlpha = 1.0;
  } else if (p.facial_hair === 'short_beard') {
    drawPath(ctx, 'M 148 242 C 152 308, 188 330, 220 330 C 252 330, 288 308, 292 242 Q 268 286 220 286 Q 172 286 148 242 Z', p.hair_hex, ink, 4.2);
  } else if (p.facial_hair === 'goatee') {
    drawPath(ctx, 'M 196 292 Q 220 282 244 292 Q 238 328 220 332 Q 202 328 196 292 Z', p.hair_hex, ink, 4.0);
  } else if (p.facial_hair === 'mustache') {
    drawPath(ctx, 'M 188 266 Q 208 252 220 262 Q 232 252 252 266 Q 234 274 220 268 Q 206 274 188 266 Z', p.hair_hex, ink, 3.8);
  }

  // Front hair silhouette per hairstyle (10 distinct designs)
  if (p.hair_style === 'short_crop') {
    drawPath(ctx, 'M 134 186 C 138 106, 302 106, 306 186 C 288 148, 258 142, 220 144 C 182 142, 152 148, 134 186 Z', grad, ink, 5.0);
  } else if (p.hair_style === 'curly_fade') {
    for (const [cx, cy, r] of [[156, 144, 24], [186, 128, 26], [220, 122, 28], [254, 128, 26], [284, 144, 24]] as const) {
      ctx.fillStyle = p.hair_hex;
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4.2;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  } else if (p.hair_style === 'messy_quiff') {
    drawPath(ctx, 'M 134 192 Q 146 112 216 96 L 240 128 L 268 104 Q 302 126 306 192 Q 272 152 238 176 L 216 146 L 182 182 Q 158 156 134 192 Z', grad, ink, 5.0);
  } else if (p.hair_style === 'slick_back') {
    drawPath(ctx, 'M 136 184 C 136 108, 304 108, 304 184 C 284 136, 156 136, 136 184 Z', grad, ink, 5.0);
    drawPath(ctx, 'M 178 134 Q 220 124 262 134', null, p.hair_highlight_hex, 4.0);
  } else if (p.hair_style === 'long_sweep') {
    drawPath(ctx, 'M 132 190 C 122 260, 124 316, 144 358 C 154 310, 156 244, 166 196 L 194 226 L 224 178 L 254 228 L 280 192 C 292 244, 294 310, 304 358 C 324 316, 326 260, 308 190 C 290 112, 150 112, 132 190 Z', grad, ink, 5.0);
  } else if (p.hair_style === 'wavy_bob') {
    drawPath(ctx, 'M 134 190 C 126 238, 138 282, 154 306 L 166 194 L 196 220 L 222 174 L 254 220 L 278 194 L 290 306 C 306 282, 318 238, 306 190 C 288 112, 152 112, 134 190 Z', grad, ink, 5.0);
  } else if (p.hair_style === 'high_ponytail' || p.hair_style === 'twin_buns') {
    drawPath(ctx, 'M 134 190 C 138 112, 302 112, 306 190 Q 264 152 222 174 L 210 148 Q 168 158 134 190 Z', grad, ink, 5.0);
  } else if (p.hair_style === 'afro_puff') {
    drawPath(ctx, 'M 138 182 C 148 136, 292 136, 302 182 C 272 152, 168 152, 138 182 Z', grad, ink, 4.6);
  } else if (p.hair_style === 'bald_clean') {
    drawPath(ctx, 'M 176 146 Q 204 132 238 140', null, '#FFFFFF', 4.5, 0.55);
  }

  // Head accessories
  if (p.accessory === 'round_glasses') {
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.2;
    ctx.fillStyle = 'rgba(255,255,255,0.16)';
    for (const gx of [184, 256]) {
      ctx.beginPath();
      ctx.arc(gx, 214, 24, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    drawPath(ctx, 'M 208 214 L 232 214 M 136 210 L 160 214 M 280 214 L 304 210', null, ink, 4.0);
  } else if (p.accessory === 'rect_glasses') {
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.2;
    ctx.fillStyle = 'rgba(255,255,255,0.16)';
    for (const gx of [158, 234]) {
      ctx.beginPath();
      ctx.roundRect(gx, 196, 48, 34, 6);
      ctx.fill();
      ctx.stroke();
    }
    drawPath(ctx, 'M 206 212 L 234 212 M 136 208 L 158 210 M 282 210 L 304 208', null, ink, 4.0);
  } else if (p.accessory === 'headphones') {
    drawPath(ctx, 'M 122 212 C 118 96, 322 96, 318 212', null, '#334155', 11.0);
    drawPath(ctx, 'M 122 212 C 118 96, 322 96, 318 212', null, accent, 4.0);
    ctx.fillStyle = '#1E293B';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.2;
    for (const hx of [112, 304]) {
      ctx.beginPath();
      ctx.roundRect(hx, 188, 24, 60, 10);
      ctx.fill();
      ctx.stroke();
    }
  } else if (p.accessory === 'beanie') {
    drawPath(ctx, 'M 128 164 C 132 76, 308 76, 312 164 Z', accent, ink, 5.0);
    ctx.fillStyle = shadeHex(accent, 0.78);
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.6;
    ctx.beginPath();
    ctx.roundRect(122, 146, 196, 30, 10);
    ctx.fill();
    ctx.stroke();
  } else if (p.accessory === 'cap') {
    drawPath(ctx, 'M 132 160 C 138 86, 302 86, 308 160 Z', accent, ink, 5.0);
    drawPath(ctx, 'M 126 156 Q 228 134 342 162 Q 230 176 126 156 Z', shadeHex(accent, 0.75), ink, 4.8);
  }
}

function paintFaceExpression(
  ctx: CanvasRenderingContext2D,
  p: CharacterPersona,
  emotion: EmotionV2,
  viseme: VisemeCode,
  isBlinking: boolean,
  gazeX: number,
  gazeY: number,
  ink: string
): void {
  const darkIris = shadeHex(p.eye_hex, 0.45);
  for (const { cx, dir } of [{ cx: 184, dir: -1 }, { cx: 256, dir: 1 }]) {
    ctx.save();
    if (isBlinking) {
      drawPath(ctx, `M ${cx - 22} 214 Q ${cx} 225 ${cx + 22} 214`, null, ink, 5.2);
    } else if (emotion === 'surprised') {
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4.2;
      ctx.beginPath();
      ctx.ellipse(cx, 214, 21, 22, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = p.eye_hex;
      ctx.beginPath();
      ctx.arc(cx + gazeX * 5, 214 + gazeY * 4, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx + gazeX * 5, 214 + gazeY * 4, 3.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(cx - 3 + gazeX * 4, 209, 2.5, 0, Math.PI * 2);
      ctx.fill();
    } else if (p.eye_style === 'comic_minimal') {
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.ellipse(cx, 214, 17, 15, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx + gazeX * 5, 214 + gazeY * 4, 5.5, 0, Math.PI * 2);
      ctx.fill();
    } else {
      const rx = p.eye_style === 'sharp_almond' ? 21 : 20;
      const ry = emotion === 'tired' || emotion === 'skeptical' ? 13 : p.eye_style === 'wide_anime' ? 20 : 17;
      ctx.fillStyle = '#FCFBF7';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.ellipse(cx, 214, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      const ix = cx + gazeX * 5;
      const iy = 215 + gazeY * 3;
      ctx.fillStyle = p.eye_hex;
      ctx.beginPath();
      ctx.ellipse(ix, iy, 11.5, Math.min(ry - 1, 14), 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = darkIris;
      ctx.beginPath();
      ctx.ellipse(ix, iy - 4, 9.5, 6, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(ix, iy, 5.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(ix - 4.5, iy - 6, 4.0, 0, Math.PI * 2);
      ctx.fill();

      // Upper lid line
      if (emotion === 'tired' || emotion === 'skeptical') {
        drawPath(ctx, `M ${cx - 23} 206 L ${cx + 23} 206`, null, ink, 6.2);
      } else {
        drawPath(ctx, `M ${cx - 22} 204 Q ${cx} 192 ${cx + 22} 204`, null, ink, 5.8);
      }
    }

    // Eyebrows
    if (emotion === 'frustrated') {
      const sl = dir * 7;
      drawPath(ctx, `M ${cx - 19} ${183 - sl} L ${cx + 19} ${183 + sl}`, null, ink, 4.8);
    } else if (emotion === 'empathetic' || emotion === 'tired') {
      const sl = -dir * 6;
      drawPath(ctx, `M ${cx - 19} ${185 - sl} Q ${cx} 178 ${cx + 19} ${185 + sl}`, null, ink, 4.2);
    } else if (emotion === 'surprised' || emotion === 'excited') {
      drawPath(ctx, `M ${cx - 18} 176 Q ${cx} 166 ${cx + 18} 176`, null, ink, 4.2);
    } else if (emotion === 'skeptical') {
      const lift = dir > 0 ? -7 : 3;
      drawPath(ctx, `M ${cx - 18} ${184 + lift} Q ${cx} ${176 + lift} ${cx + 18} ${184 + lift}`, null, ink, 4.4);
    } else {
      drawPath(ctx, `M ${cx - 18} 184 Q ${cx} 177 ${cx + 18} 184`, null, ink, 4.0);
    }
    ctx.restore();
  }

  // Emotion-aware mouth & viseme sync
  const interior = '#612232';
  const tongue = '#E6687A';
  const isNeg = emotion === 'frustrated' || emotion === 'tired' || emotion === 'skeptical';
  if (viseme === 'closed') {
    if (emotion === 'warm' || emotion === 'excited' || emotion === 'confident') {
      drawPath(ctx, 'M 202 270 Q 220 284 238 270', null, ink, 4.0);
    } else if (emotion === 'surprised') {
      ctx.fillStyle = interior;
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.ellipse(220, 274, 8, 10, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (isNeg) {
      drawPath(ctx, 'M 205 276 Q 220 270 235 276', null, ink, 4.0);
    } else {
      drawPath(ctx, 'M 206 273 Q 220 277 234 273', null, ink, 3.8);
    }
  } else if (viseme === 'aa') {
    if (isNeg) {
      drawPath(ctx, 'M 204 274 Q 220 266 236 274 Q 234 288 220 288 Q 206 288 204 274 Z', interior, ink, 3.8);
    } else {
      drawPath(ctx, 'M 202 268 L 238 268 Q 236 292 220 292 Q 204 292 202 268 Z', interior, ink, 3.8);
      drawPath(ctx, 'M 208 282 Q 220 277 232 282 Q 225 290 220 290 Q 215 290 208 282 Z', tongue, null, 0);
    }
  } else if (viseme === 'oh') {
    ctx.fillStyle = interior;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3.8;
    ctx.beginPath();
    ctx.ellipse(220, 275, 10, 12, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === 'ou') {
    ctx.fillStyle = interior;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3.8;
    ctx.beginPath();
    ctx.ellipse(220, 275, 6.5, 8.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === 'ee') {
    ctx.fillStyle = '#FFFFFF';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3.6;
    ctx.beginPath();
    ctx.roundRect(204, 269, 32, 11, 5);
    ctx.fill();
    ctx.stroke();
  } else {
    drawPath(ctx, 'M 206 270 L 234 270 Q 232 282 220 282 Q 208 282 206 270 Z', interior, ink, 3.6);
  }
}

function paintHand(ctx: CanvasRenderingContext2D, shape: HandShape, skinHex: string, ink: string, accent: string, isLeft: boolean): void {
  ctx.save();
  if (isLeft) {
    ctx.translate(96, 0);
    ctx.scale(-1, 1);
  }
  if (shape === 'point') {
    drawPath(ctx, 'M 28 46 Q 28 28 46 28 L 82 28 Q 90 28 90 36 Q 90 44 82 44 L 62 46 L 62 66 Q 46 72 30 62 Z', skinHex, ink, 4.2);
  } else if (shape === 'thumbs') {
    drawPath(ctx, 'M 28 44 Q 30 32 42 32 L 42 14 Q 42 6 50 6 Q 58 6 58 14 L 58 34 L 68 38 Q 74 52 62 64 L 34 64 Z', skinHex, ink, 4.2);
  } else if (shape === 'fist') {
    drawPath(ctx, 'M 28 36 Q 30 24 48 24 Q 68 24 68 42 Q 68 64 48 64 Q 28 64 28 46 Z', skinHex, ink, 4.2);
  } else if (shape === 'pinch') {
    drawPath(ctx, 'M 28 44 Q 32 24 52 24 L 74 30 Q 78 38 66 44 L 62 62 Q 44 68 28 58 Z', skinHex, ink, 4.2);
  } else if (shape === 'cup') {
    // Holding ceramic mug prop
    drawPath(ctx, 'M 42 12 L 84 12 L 80 62 L 46 62 Z', '#FFFFFF', ink, 4.2);
    drawPath(ctx, 'M 46 18 L 80 18', null, accent, 5.0);
    drawPath(ctx, 'M 28 34 Q 42 26 56 34 L 56 58 Q 42 66 28 54 Z', skinHex, ink, 4.2);
  } else {
    // Expressive open palm with thumb
    drawPath(ctx, 'M 28 44 Q 28 28 42 24 L 46 12 Q 53 10 55 18 L 54 28 L 76 28 Q 84 32 82 40 L 78 58 Q 64 68 38 64 Q 26 58 28 44 Z', skinHex, ink, 4.2);
  }
  ctx.restore();
}

export const Articulated25DRig: React.FC<Articulated25DRigProps> = ({
  persona,
  action,
  visemes = [],
  beatStartFrame,
  durationFrames,
  impactOffsetFrames,
  inkColor = '#1B1620',
  accentColor = '#E65100',
  position = [-0.42, -0.30, 0],
  scale = 1.02,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const absFrame = beatStartFrame + frame;
  const mi = action.motion_intensity ?? 0.75;

  // 1. Static cached textures built ONCE per persona (zero per-frame canvas thrashing)
  const staticTex = useMemo(() => {
    const sleeveS = shadeHex(persona.outfit_top_hex, 0.88);
    const torso = makeCanvasTex(440, 520, (ctx) => paintTorsoCanvas(ctx, persona, inkColor, accentColor));
    const backHair = makeCanvasTex(440, 500, (ctx) => paintHeadAndHairCanvas(ctx, persona, inkColor, accentColor, 'back'));
    const frontHead = makeCanvasTex(440, 380, (ctx) => paintHeadAndHairCanvas(ctx, persona, inkColor, accentColor, 'front'));

    const upperArm = makeCanvasTex(110, 220, (ctx) => {
      drawPath(ctx, 'M 28 32 A 27 27 0 0 1 82 32 L 78 190 A 23 23 0 0 1 32 190 Z', persona.outfit_top_hex, null, 0);
      drawPath(ctx, 'M 28 36 L 32 186 M 82 36 L 78 186', null, inkColor, 4.8);
    });
    const forearm = makeCanvasTex(110, 210, (ctx) => {
      drawPath(ctx, 'M 32 28 A 23 23 0 0 1 78 28 L 74 178 Q 55 185 36 178 Z', persona.outfit_top_hex, null, 0);
      drawPath(ctx, 'M 32 30 L 36 178 Q 55 185 74 178 L 78 30', null, inkColor, 4.8);
    });

    const handsL: Record<HandShape, ReturnType<typeof makeCrispCutoutTexture>> = {
      open: makeCanvasTex(96, 80, (c) => paintHand(c, 'open', persona.skin_hex, inkColor, accentColor, true)),
      point: makeCanvasTex(96, 80, (c) => paintHand(c, 'point', persona.skin_hex, inkColor, accentColor, true)),
      fist: makeCanvasTex(96, 80, (c) => paintHand(c, 'fist', persona.skin_hex, inkColor, accentColor, true)),
      thumbs: makeCanvasTex(96, 80, (c) => paintHand(c, 'thumbs', persona.skin_hex, inkColor, accentColor, true)),
      pinch: makeCanvasTex(96, 80, (c) => paintHand(c, 'pinch', persona.skin_hex, inkColor, accentColor, true)),
      cup: makeCanvasTex(96, 80, (c) => paintHand(c, 'cup', persona.skin_hex, inkColor, accentColor, true)),
    };
    const handsR: Record<HandShape, ReturnType<typeof makeCrispCutoutTexture>> = {
      open: makeCanvasTex(96, 80, (c) => paintHand(c, 'open', persona.skin_hex, inkColor, accentColor, false)),
      point: makeCanvasTex(96, 80, (c) => paintHand(c, 'point', persona.skin_hex, inkColor, accentColor, false)),
      fist: makeCanvasTex(96, 80, (c) => paintHand(c, 'fist', persona.skin_hex, inkColor, accentColor, false)),
      thumbs: makeCanvasTex(96, 80, (c) => paintHand(c, 'thumbs', persona.skin_hex, inkColor, accentColor, false)),
      pinch: makeCanvasTex(96, 80, (c) => paintHand(c, 'pinch', persona.skin_hex, inkColor, accentColor, false)),
      cup: makeCanvasTex(96, 80, (c) => paintHand(c, 'cup', persona.skin_hex, inkColor, accentColor, false)),
    };

    return { torso, backHair, frontHead, upperArm, forearm, handsL, handsR };
  }, [persona, inkColor, accentColor]);

  useEffect(() => {
    return () => {
      for (const b of [staticTex.torso, staticTex.backHair, staticTex.frontHead, staticTex.upperArm, staticTex.forearm]) {
        b.texture.dispose();
        b.depthMaterial.dispose();
      }
      for (const d of [staticTex.handsL, staticTex.handsR]) {
        Object.values(d).forEach((b) => {
          b.texture.dispose();
          b.depthMaterial.dispose();
        });
      }
    };
  }, [staticTex]);

  // 2. Smooth keyframe blend across beat (anticipation -> peak at impact -> follow-through)
  const blendTrigger = Math.max(4, Math.min(durationFrames - 6, impactOffsetFrames > 2 ? impactOffsetFrames - 2 : Math.round(durationFrames * 0.42)));
  const gestureSpring = spring({
    frame: Math.max(0, frame - blendTrigger),
    fps,
    config: { damping: 14, stiffness: 110, mass: 0.8 },
  });
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 120, mass: 0.7 },
  });

  const g0 = GESTURE_TARGETS[action.gesture_start] || GESTURE_TARGETS.relaxed_idle;
  const g1 = GESTURE_TARGETS[action.gesture_end] || GESTURE_TARGETS.palm_present;
  const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

  // Speech-coupled micro-gestures so arms/head stay alive even during steady holds
  const talkPulse = Math.sin(frame * 0.24) * 0.045 * mi;
  const breatheY = Math.sin(frame * 0.11) * 0.022 * mi;
  const shL = lerp(g0.shL, g1.shL, gestureSpring) + talkPulse * 0.7;
  const elL = lerp(g0.elL, g1.elL, gestureSpring) - talkPulse * 0.5;
  const shR = lerp(g0.shR, g1.shR, gestureSpring) - talkPulse;
  const elR = lerp(g0.elR, g1.elR, gestureSpring) + talkPulse * 0.9;
  const torsoZ = lerp(g0.torsoZ, g1.torsoZ, gestureSpring) + Math.sin(frame * 0.08) * 0.015 * mi;
  const headZ = lerp(g0.headZ, g1.headZ, gestureSpring) + Math.sin(frame * 0.19) * 0.028 * mi;
  const backHairLagZ = headZ * 0.65 + Math.sin((frame - 3) * 0.14) * 0.025 * mi;
  const liftL = lerp(g0.liftL, g1.liftL, gestureSpring);
  const liftR = lerp(g0.liftR, g1.liftR, gestureSpring);
  const slumpY = lerp(g0.slumpY, g1.slumpY, gestureSpring);

  // Active lip-sync viseme & irregular natural blinking
  let activeViseme: VisemeCode = 'closed';
  for (const v of visemes) {
    if (absFrame >= v.start_frame && absFrame <= v.end_frame) {
      activeViseme = v.viseme;
      break;
    }
  }
  const activeEmotion = gestureSpring >= 0.5 ? action.emotion_end : action.emotion_start;
  const blinkMod = absFrame % 83;
  const isBlinking = blinkMod === 40 || blinkMod === 41 || blinkMod === 42;

  const gazeX = action.gaze_target === 'prop_right' ? 0.85 : action.gaze_target === 'prop_left' ? -0.85 : 0;
  const gazeY = action.gaze_target === 'up_think' ? -0.7 : action.gaze_target === 'down_glance' ? 0.7 : 0;
  const headTurnY = action.gaze_target === 'prop_right' ? 0.12 : action.gaze_target === 'prop_left' ? -0.12 : 0;

  const faceTex = useMemo(() => {
    return makeCanvasTex(440, 380, (ctx) =>
      paintFaceExpression(ctx, persona, activeEmotion, activeViseme, isBlinking, gazeX, gazeY, inkColor)
    );
  }, [persona, activeEmotion, activeViseme, isBlinking, gazeX, gazeY, inkColor]);

  useEffect(() => {
    return () => {
      faceTex.texture.dispose();
      faceTex.depthMaterial.dispose();
    };
  }, [faceTex]);

  const activeHandL = gestureSpring >= 0.5 ? g1.handL : g0.handL;
  const activeHandR = gestureSpring >= 0.5 ? g1.handR : g0.handR;
  const enterY = interpolate(enterSpring, [0, 1], [-0.18, 0]);
  const shoulderW = persona.body_build === 'broad' ? 0.38 : persona.body_build === 'slim' ? 0.30 : 0.34;

  return (
    <group
      position={[position[0], position[1] + breatheY + slumpY + enterY, position[2]]}
      scale={[scale, scale, 1]}
      rotation={[0, 0, torsoZ]}
    >
      {/* Torso + Legs */}
      <mesh position={[0, -0.05, 0.0]} castShadow customDepthMaterial={staticTex.torso.depthMaterial}>
        <planeGeometry args={[1.65, 1.95]} />
        <meshStandardMaterial map={staticTex.torso.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
      </mesh>

      {/* Left 2-Bone Arm (Shoulder -> UpperArm -> Elbow -> Forearm -> Hand) */}
      <group position={[-shoulderW + 0.02, 0.32 + liftL, -0.03]} rotation={[0, 0, shL]}>
        <mesh position={[0, -0.25, 0]} castShadow customDepthMaterial={staticTex.upperArm.depthMaterial}>
          <planeGeometry args={[0.38, 0.72]} />
          <meshStandardMaterial map={staticTex.upperArm.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
        </mesh>
        <group position={[0, -0.52, 0.06]} rotation={[0, 0, elL]}>
          <mesh position={[0, -0.23, 0]} castShadow customDepthMaterial={staticTex.forearm.depthMaterial}>
            <planeGeometry args={[0.36, 0.66]} />
            <meshStandardMaterial map={staticTex.forearm.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
          </mesh>
          <mesh position={[0, -0.52, 0.01]} castShadow customDepthMaterial={staticTex.handsL[activeHandL].depthMaterial}>
            <planeGeometry args={[0.34, 0.28]} />
            <meshStandardMaterial map={staticTex.handsL[activeHandL].texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
          </mesh>
        </group>
      </group>

      {/* Head + Secondary Back Hair + Face Expression */}
      <group position={[0, 0.56, 0.04]} rotation={[0, headTurnY, headZ]}>
        <mesh position={[0, 0.30, -0.10]} rotation={[0, 0, backHairLagZ - headZ]} castShadow customDepthMaterial={staticTex.backHair.depthMaterial}>
          <planeGeometry args={[1.65, 1.88]} />
          <meshStandardMaterial map={staticTex.backHair.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[0, 0.44, 0.01]} castShadow customDepthMaterial={staticTex.frontHead.depthMaterial}>
          <planeGeometry args={[1.65, 1.42]} />
          <meshStandardMaterial map={staticTex.frontHead.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[0, 0.44, 0.025]}>
          <planeGeometry args={[1.65, 1.42]} />
          <meshStandardMaterial map={faceTex.texture} transparent alphaTest={0.2} roughness={0.9} side={THREE.DoubleSide} />
        </mesh>
      </group>

      {/* Right 2-Bone Arm (Shoulder tucked behind torso seam, forearm & hand forward) */}
      <group position={[shoulderW - 0.02, 0.32 + liftR, -0.025]} rotation={[0, 0, shR]}>
        <mesh position={[0, -0.25, 0]} castShadow customDepthMaterial={staticTex.upperArm.depthMaterial}>
          <planeGeometry args={[0.38, 0.72]} />
          <meshStandardMaterial map={staticTex.upperArm.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
        </mesh>
        <group position={[0, -0.52, 0.065]} rotation={[0, 0, elR]}>
          <mesh position={[0, -0.23, 0]} castShadow customDepthMaterial={staticTex.forearm.depthMaterial}>
            <planeGeometry args={[0.36, 0.66]} />
            <meshStandardMaterial map={staticTex.forearm.texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
          </mesh>
          <mesh position={[0, -0.52, 0.015]} castShadow customDepthMaterial={staticTex.handsR[activeHandR].depthMaterial}>
            <planeGeometry args={[0.34, 0.28]} />
            <meshStandardMaterial map={staticTex.handsR[activeHandR].texture} transparent alphaTest={0.45} roughness={0.92} side={THREE.DoubleSide} />
          </mesh>
        </group>
      </group>
    </group>
  );
};
