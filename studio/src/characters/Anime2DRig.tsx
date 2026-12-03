import React, { useEffect, useMemo } from 'react';
import { useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import {
  CharacterPalette,
  EmotionType,
  PoseType,
  VisemeCode,
  VisemeSpan,
} from '../types';
import { KAMISHIBAI_STYLE, quantizeFrameOnTwos } from '../styles/StyleBible';
import { applyPaperCutFinish, makeCrispCutoutTexture } from '../utils/paperFinish';

interface Anime2DRigProps {
  palette: CharacterPalette;
  pose: PoseType;
  emotion: EmotionType;
  visemes?: VisemeSpan[];
  beatStartFrame?: number;
  position?: [number, number, number];
  scale?: number;
  flipX?: boolean;
  showMangaBadge?: boolean;
}

function shadeHex(hex: string, factor: number): string {
  const clean = hex.replace('#', '');
  const n = parseInt(clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean, 16);
  const r = Math.max(0, Math.min(255, Math.round(((n >> 16) & 255) * factor)));
  const g = Math.max(0, Math.min(255, Math.round(((n >> 8) & 255) * factor)));
  const b = Math.max(0, Math.min(255, Math.round((n & 255) * factor)));
  return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
}

function fillStrokePath(
  ctx: CanvasRenderingContext2D,
  d: string,
  fill: string | CanvasGradient | null,
  stroke: string | null = KAMISHIBAI_STYLE.inkColor,
  lineWidth = 5.2,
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
  if (stroke && lineWidth > 0) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lineWidth;
    ctx.stroke(p);
  }
  ctx.restore();
}

function drawHairBack(
  ctx: CanvasRenderingContext2D,
  style: CharacterPalette['hair_style'],
  grad: CanvasGradient,
  fillHex: string,
  ink: string
): void {
  const shadow = shadeHex(fillHex, 0.78);
  if (style === 'long_sweep') {
    fillStrokePath(
      ctx,
      'M 185 210 C 145 310, 145 480, 175 620 L 240 575 L 255 640 L 320 595 L 385 640 L 400 575 L 465 620 C 495 480, 495 310, 455 210 C 430 120, 210 120, 185 210 Z',
      grad,
      ink,
      5.5
    );
    fillStrokePath(
      ctx,
      'M 205 260 C 190 400, 195 505, 225 570 L 415 570 C 445 505, 450 400, 435 260 Z',
      shadow,
      null,
      0,
      0.55
    );
  } else if (style === 'bob') {
    fillStrokePath(
      ctx,
      'M 186 225 C 158 310, 166 405, 206 435 L 250 418 L 390 418 L 434 435 C 474 405, 482 310, 454 225 C 432 125, 208 125, 186 225 Z',
      grad,
      ink,
      5.5
    );
    fillStrokePath(ctx, 'M 210 295 Q 320 355 430 295 L 420 408 L 220 408 Z', shadow, null, 0, 0.5);
  } else if (style === 'messy') {
    fillStrokePath(
      ctx,
      'M 192 225 L 154 252 L 182 292 L 152 340 L 198 362 L 210 415 L 430 415 L 442 362 L 488 340 L 458 292 L 486 252 L 448 225 C 432 122, 208 122, 192 225 Z',
      grad,
      ink,
      5.5
    );
  } else {
    fillStrokePath(
      ctx,
      'M 192 248 Q 160 278 182 325 Q 158 355 204 378 L 222 404 L 418 404 L 436 378 Q 482 355 458 325 Q 480 278 448 248 C 436 146, 204 146, 192 248 Z',
      grad,
      ink,
      5.4
    );
    fillStrokePath(ctx, 'M 212 252 L 428 252 L 410 392 L 230 392 Z', shadow, null, 0, 0.42);
  }
}

function drawHairFront(
  ctx: CanvasRenderingContext2D,
  style: CharacterPalette['hair_style'],
  grad: CanvasGradient,
  fillHex: string,
  ink: string,
  swayDeg: number
): void {
  ctx.save();
  ctx.translate(320, 200);
  ctx.rotate((swayDeg * Math.PI) / 180);
  ctx.translate(-320, -200);

  const locksD =
    style === 'bob'
      ? 'M 198 228 C 192 288, 206 342, 224 378 C 232 325, 232 270, 238 232 L 255 282 L 278 226 L 308 292 L 328 222 L 362 286 L 385 224 L 402 232 C 408 270, 408 325, 416 378 C 434 342, 448 288, 442 228 C 425 148, 215 148, 198 228 Z'
      : style === 'long_sweep'
        ? 'M 196 226 C 180 312, 186 410, 210 475 C 224 415, 226 320, 238 238 L 272 284 L 315 216 L 352 296 L 398 230 C 412 315, 416 415, 430 475 C 454 410, 460 312, 444 226 C 424 144, 216 144, 196 226 Z'
        : 'M 198 232 Q 190 282 200 326 Q 214 282 224 260 Q 230 302 242 332 Q 256 286 268 250 Q 288 286 306 312 Q 320 274 330 240 Q 350 284 366 314 Q 382 276 394 248 Q 408 294 420 330 Q 430 286 436 258 Q 446 292 454 322 Q 452 274 442 232 C 426 144, 214 144, 198 232 Z';

  fillStrokePath(ctx, locksD, grad, ink, 5.0);
  fillStrokePath(
    ctx,
    'M 198 236 C 204 136, 436 136, 442 236 C 436 184, 386 156, 320 156 C 254 156, 204 184, 198 236 Z',
    grad,
    ink,
    5.2
  );
  // Anime angel-ring specular highlight
  fillStrokePath(
    ctx,
    'M 244 184 Q 282 169 318 180 Q 354 169 396 184 Q 358 192 320 188 Q 282 192 244 184 Z',
    '#FFFDF8',
    null,
    0,
    0.58
  );

  if (style === 'spiky' || style === 'messy') {
    fillStrokePath(ctx, 'M 318 148 Q 294 94 342 78 Q 326 110 334 148 Z', fillHex, ink, 4.8);
  }
  ctx.restore();
}

function drawOutfit(
  ctx: CanvasRenderingContext2D,
  style: CharacterPalette['outfit_style'],
  topHex: string,
  bottomHex: string,
  accentHex: string,
  skinHex: string,
  ink: string
): void {
  const topShadow = shadeHex(topHex, 0.8);
  const botShadow = shadeHex(bottomHex, 0.78);

  // Lower pants/skirt silhouette
  fillStrokePath(
    ctx,
    'M 232 630 L 408 630 L 432 805 L 336 805 L 324 705 L 316 705 L 304 805 L 208 805 Z',
    bottomHex,
    ink,
    5.5
  );
  fillStrokePath(ctx, 'M 232 630 L 270 630 L 260 805 L 208 805 Z', botShadow, null, 0, 0.55);
  ctx.fillStyle = shadeHex(bottomHex, 0.65);
  ctx.strokeStyle = ink;
  ctx.lineWidth = 4.5;
  ctx.beginPath();
  ctx.roundRect(230, 616, 180, 22, 4);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = accentHex;
  ctx.beginPath();
  ctx.roundRect(304, 614, 32, 26, 4);
  ctx.fill();
  ctx.stroke();

  // Neck + chin shadow
  fillStrokePath(ctx, 'M 290 365 L 350 365 L 356 436 L 284 436 Z', skinHex, ink, 5.0);
  fillStrokePath(ctx, 'M 290 375 Q 320 402 350 375 L 352 402 Q 320 416 288 402 Z', shadeHex(skinHex, 0.84), null, 0);

  if (style === 'blazer') {
    fillStrokePath(ctx, 'M 244 426 L 396 426 L 412 624 L 228 624 Z', '#FBF9F4', ink, 5.2);
    fillStrokePath(ctx, 'M 320 432 L 308 465 L 320 575 L 332 465 Z', accentHex, ink, 4.2);
    fillStrokePath(ctx, 'M 218 424 L 292 424 L 302 624 L 210 624 Z', topHex, ink, 5.5);
    fillStrokePath(ctx, 'M 422 424 L 348 424 L 338 624 L 430 624 Z', topHex, ink, 5.5);
    fillStrokePath(ctx, 'M 290 424 L 252 442 L 292 534 Z', topShadow, ink, 4.2);
    fillStrokePath(ctx, 'M 350 424 L 388 442 L 348 534 Z', topShadow, ink, 4.2);
  } else if (style === 'trenchcoat') {
    fillStrokePath(ctx, 'M 220 420 L 420 420 L 444 745 L 196 745 Z', topHex, ink, 5.5);
    fillStrokePath(ctx, 'M 220 420 L 275 420 L 258 745 L 196 745 Z', topShadow, null, 0, 0.55);
    fillStrokePath(ctx, 'M 282 418 L 320 468 L 258 488 Z', topShadow, ink, 4.5);
    fillStrokePath(ctx, 'M 358 418 L 320 468 L 382 488 Z', topShadow, ink, 4.5);
    ctx.fillStyle = accentHex;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.roundRect(218, 558, 204, 20, 5);
    ctx.fill();
    ctx.stroke();
  } else if (style === 'tshirt') {
    fillStrokePath(ctx, 'M 224 426 Q 320 452 416 426 L 414 624 L 226 624 Z', topHex, ink, 5.5);
    fillStrokePath(ctx, 'M 278 428 Q 320 462 362 428', null, accentHex, 8.0);
    fillStrokePath(ctx, 'M 226 440 L 265 440 L 255 622 L 226 622 Z', topShadow, null, 0, 0.5);
  } else {
    // Anime Hoodie
    fillStrokePath(ctx, 'M 218 424 Q 320 448 422 424 L 416 626 L 224 626 Z', topHex, ink, 5.5);
    fillStrokePath(ctx, 'M 222 440 L 268 440 L 260 622 L 224 622 Z', topShadow, null, 0, 0.55);
    fillStrokePath(
      ctx,
      'M 255 415 Q 320 462 385 415 Q 398 442 368 456 Q 320 475 272 456 Q 242 442 255 415 Z',
      topShadow,
      ink,
      5.0
    );
    fillStrokePath(ctx, 'M 252 536 L 388 536 L 398 614 L 242 614 Z', topShadow, ink, 4.2);
    fillStrokePath(ctx, 'M 298 454 L 294 518', null, accentHex, 6.0);
    fillStrokePath(ctx, 'M 342 454 L 346 518', null, accentHex, 6.0);
  }
}

function drawEyesAndBrows(
  ctx: CanvasRenderingContext2D,
  emotion: EmotionType,
  eyeHex: string,
  ink: string,
  isBlinking: boolean
): void {
  const darkIris = shadeHex(eyeHex, 0.42);
  const brightIris = shadeHex(eyeHex, 1.35);

  for (const { cx, dir } of [{ cx: 274, dir: -1 }, { cx: 366, dir: 1 }]) {
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    if (isBlinking) {
      fillStrokePath(ctx, `M ${cx - 28} 296 Q ${cx} 308 ${cx + 28} 296`, null, ink, 6.0);
    } else if (emotion === 'shocked') {
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.ellipse(cx, 295, 28, 29, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = eyeHex;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(cx, 296, 8.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx, 296, 3.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(cx - 4, 291, 2.6, 0, Math.PI * 2);
      ctx.fill();
    } else if (emotion === 'smug') {
      fillStrokePath(
        ctx,
        `M ${cx - 27} 286 L ${cx + 27} 286 Q ${cx + 25} 316 ${cx} 316 Q ${cx - 25} 316 ${cx - 27} 286 Z`,
        '#FCFBF7',
        ink,
        4.0
      );
      ctx.fillStyle = eyeHex;
      ctx.beginPath();
      ctx.ellipse(cx, 299, 14, 15, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx, 298, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(cx - 5, 291, 4.5, 0, Math.PI * 2);
      ctx.fill();
      fillStrokePath(ctx, `M ${cx - 30} 286 L ${cx + 30} 286`, null, ink, 8.0);
    } else if (emotion === 'angry') {
      const slant = dir * 8;
      fillStrokePath(
        ctx,
        `M ${cx - 26} ${288 - slant} L ${cx + 26} ${288 + slant} Q ${cx + 24} 314 ${cx} 314 Q ${cx - 24} 314 ${cx - 26} ${288 - slant} Z`,
        '#FCFBF7',
        ink,
        4.0
      );
      ctx.fillStyle = eyeHex;
      ctx.beginPath();
      ctx.ellipse(cx, 299, 13, 15, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx, 299, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(cx - 5, 292, 4, 0, Math.PI * 2);
      ctx.fill();
      fillStrokePath(ctx, `M ${cx - 29} ${285 - slant} L ${cx + 29} ${285 + slant}`, null, ink, 7.5);
    } else {
      ctx.fillStyle = '#FCFBF7';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.ellipse(cx, 296, 25, 23, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = eyeHex;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.ellipse(cx, 298, 15, 19, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = darkIris;
      ctx.beginPath();
      ctx.ellipse(cx, 291, 13, 9, 0, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = brightIris;
      ctx.globalAlpha = 0.72;
      ctx.beginPath();
      ctx.ellipse(cx, 307, 10, 5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1.0;

      ctx.fillStyle = ink;
      ctx.beginPath();
      ctx.arc(cx, 299, 6.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(cx - 6, 288, 5.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(cx + 6, 306, 2.8, 0, Math.PI * 2);
      ctx.fill();

      fillStrokePath(ctx, `M ${cx - 29} 284 Q ${cx} 269 ${cx + 29} 284`, null, ink, 7.2);
    }

    // Eyebrows
    if (emotion === 'angry') {
      const dy = dir * 10;
      fillStrokePath(ctx, `M ${cx - 24} ${255 - dy} L ${cx + 24} ${255 + dy}`, null, ink, 5.2);
    } else if (emotion === 'sad') {
      const dy = -dir * 8;
      fillStrokePath(ctx, `M ${cx - 24} ${258 - dy} Q ${cx} 248 ${cx + 24} ${258 + dy}`, null, ink, 4.5);
    } else if (emotion === 'shocked') {
      fillStrokePath(ctx, `M ${cx - 22} 246 Q ${cx} 234 ${cx + 22} 246`, null, ink, 4.5);
    } else if (emotion === 'smug') {
      const lift = dir > 0 ? -7 : 3;
      fillStrokePath(ctx, `M ${cx - 23} ${256 + lift} Q ${cx} ${248 + lift} ${cx + 23} ${258 + lift}`, null, ink, 4.5);
    } else {
      fillStrokePath(ctx, `M ${cx - 23} 256 Q ${cx} 248 ${cx + 23} 256`, null, ink, 4.2);
    }
    ctx.restore();
  }
}

function drawMouth(ctx: CanvasRenderingContext2D, viseme: VisemeCode, emotion: EmotionType, ink: string): void {
  const tongue = '#E6687A';
  const interior = '#612232';

  if (viseme === 'closed') {
    if (emotion === 'smug') {
      fillStrokePath(ctx, 'M 304 352 Q 324 358 340 346', null, ink, 4.2);
    } else if (emotion === 'angry') {
      fillStrokePath(ctx, 'M 302 355 Q 320 347 338 355', null, ink, 4.5);
    } else if (emotion === 'sad') {
      fillStrokePath(ctx, 'M 306 356 Q 320 349 334 356', null, ink, 4.0);
    } else if (emotion === 'shocked') {
      ctx.fillStyle = interior;
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(320, 353, 9, 12, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (emotion === 'excited') {
      fillStrokePath(ctx, 'M 301 348 Q 320 364 339 348', null, ink, 4.2);
    } else {
      fillStrokePath(ctx, 'M 307 351 Q 320 356 333 351', null, ink, 3.8);
    }
    return;
  }

  if (viseme === 'aa') {
    fillStrokePath(ctx, 'M 302 346 L 338 346 Q 336 372 320 372 Q 304 372 302 346 Z', interior, ink, 4.0);
    fillStrokePath(ctx, 'M 308 361 Q 320 355 332 361 Q 325 370 320 370 Q 315 370 308 361 Z', tongue, null, 0);
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(307, 347, 26, 5);
  } else if (viseme === 'oh') {
    ctx.fillStyle = interior;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.ellipse(320, 355, 11, 13, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === 'ou') {
    ctx.fillStyle = interior;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.ellipse(320, 354, 7, 9, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === 'ee') {
    ctx.fillStyle = '#FFFFFF';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3.8;
    ctx.beginPath();
    ctx.roundRect(303, 347, 34, 12, 5);
    ctx.fill();
    ctx.stroke();
  } else {
    fillStrokePath(ctx, 'M 305 348 L 335 348 Q 333 361 320 361 Q 307 361 305 348 Z', interior, ink, 3.8);
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(308, 349, 24, 4);
  }
}

function drawArmsAndPose(
  ctx: CanvasRenderingContext2D,
  pose: PoseType,
  topHex: string,
  skinHex: string,
  accentHex: string,
  ink: string,
  popJitter: number
): void {
  const sleeveShadow = shadeHex(topHex, 0.8);
  const drawCircleHand = (cx: number, cy: number, r = 16) => {
    ctx.fillStyle = skinHex;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  };

  if (pose === 'sword_slash') {
    fillStrokePath(ctx, 'M 222 436 L 160 520 L 188 538 L 236 472 Z', sleeveShadow, ink, 5.2);
    drawCircleHand(168, 532, 17);
    ctx.save();
    ctx.translate(415, 445);
    ctx.rotate(((-14 + popJitter * 4) * Math.PI) / 180);
    ctx.translate(-415, -445);
    fillStrokePath(ctx, 'M 412 434 L 512 372 L 528 402 L 426 472 Z', topHex, ink, 5.2);
    fillStrokePath(ctx, 'M 505 365 L 628 155 L 612 144 L 488 354 Z', '#FBF9F4', ink, 4.5);
    fillStrokePath(ctx, 'M 497 360 L 618 152', null, accentHex, 3.5);
    drawCircleHand(516, 384, 18);
    ctx.restore();
  } else if (pose === 'pointing') {
    fillStrokePath(ctx, 'M 224 434 L 182 554 L 214 564 L 240 478 Z', sleeveShadow, ink, 5.2);
    drawCircleHand(195, 566, 16);
    ctx.save();
    ctx.translate(412, 440);
    ctx.rotate(((-4 + popJitter * 3) * Math.PI) / 180);
    ctx.translate(-412, -440);
    fillStrokePath(ctx, 'M 410 434 L 538 398 L 544 432 L 424 472 Z', topHex, ink, 5.2);
    drawCircleHand(546, 414, 16);
    ctx.fillStyle = skinHex;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.roundRect(548, 402, 42, 12, 6);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  } else if (pose === 'shocked') {
    fillStrokePath(ctx, 'M 224 436 L 144 374 L 166 346 L 238 416 Z', topHex, ink, 5.2);
    drawCircleHand(152, 354, 18);
    fillStrokePath(ctx, 'M 416 436 L 496 374 L 474 346 L 402 416 Z', topHex, ink, 5.2);
    drawCircleHand(488, 354, 18);
  } else if (pose === 'arms_crossed') {
    fillStrokePath(ctx, 'M 218 432 L 194 522 L 348 538 L 352 504 L 234 494 L 242 448 Z', topHex, ink, 5.2);
    fillStrokePath(ctx, 'M 422 432 L 446 522 L 292 538 L 288 504 L 406 494 L 398 448 Z', sleeveShadow, ink, 5.2);
    drawCircleHand(288, 521, 15);
    drawCircleHand(352, 521, 15);
  } else {
    fillStrokePath(ctx, 'M 222 434 L 178 574 L 210 584 L 238 476 Z', topHex, ink, 5.2);
    drawCircleHand(192, 586, 16);
    fillStrokePath(ctx, 'M 418 434 L 462 574 L 430 584 L 402 476 Z', topHex, ink, 5.2);
    drawCircleHand(448, 586, 16);
  }
}

function renderCharacterCanvasSync(
  palette: CharacterPalette,
  pose: PoseType,
  emotion: EmotionType,
  viseme: VisemeCode,
  isBlinking: boolean,
  qFrame: number,
  showMangaBadge: boolean
): HTMLCanvasElement {
  const w = 768;
  const h = 1008;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;
  ctx.scale(w / 640, h / 840);

  const ink = KAMISHIBAI_STYLE.inkColor;
  const skinShadow = shadeHex(palette.skin_hex, 0.87);
  const headTilt = pose === 'head_tilt' ? -8.5 : pose === 'shocked' ? 3 : 0;
  const swayDeg = Math.sin(qFrame * 0.16) * 1.4;
  const popJitter = Math.sin(qFrame * 0.4);
  const blushAlpha = emotion === 'excited' || emotion === 'shocked' || emotion === 'smug' ? 0.52 : 0.28;

  const hairGrad = ctx.createLinearGradient(0, 120, 0, 620);
  hairGrad.addColorStop(0, palette.hair_hex);
  hairGrad.addColorStop(0.68, palette.hair_hex);
  hairGrad.addColorStop(1, palette.hair_tip_hex);

  // Back Hair
  ctx.save();
  ctx.translate(320, 340);
  ctx.rotate((headTilt * Math.PI) / 180);
  ctx.translate(-320, -340);
  drawHairBack(ctx, palette.hair_style, hairGrad, palette.hair_hex, ink);
  ctx.restore();

  // Torso & Outfit
  drawOutfit(
    ctx,
    palette.outfit_style,
    palette.outfit_top_hex,
    palette.outfit_bottom_hex,
    palette.accent_hex,
    palette.skin_hex,
    ink
  );

  // Head + Facial Features
  ctx.save();
  ctx.translate(320, 340);
  ctx.rotate((headTilt * Math.PI) / 180);
  ctx.translate(-320, -340);

  // Ears
  ctx.fillStyle = palette.skin_hex;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 4.5;
  for (const ex of [206, 434]) {
    ctx.beginPath();
    ctx.ellipse(ex, 304, 14, 22, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  // Face silhouette + 1-step cel cheek shadow
  fillStrokePath(
    ctx,
    'M 212 240 C 210 155, 430 155, 428 240 C 428 312, 412 345, 372 375 C 344 394, 330 398, 320 398 C 310 398, 296 394, 268 375 C 228 345, 212 312, 212 240 Z',
    palette.skin_hex,
    ink,
    5.2
  );
  fillStrokePath(
    ctx,
    'M 215 268 C 220 326, 240 356, 282 380 L 296 382 C 260 352, 246 318, 242 260 Z',
    skinShadow,
    null,
    0,
    0.58
  );

  // Soft anime blush
  ctx.save();
  ctx.globalAlpha = blushAlpha;
  ctx.fillStyle = KAMISHIBAI_STYLE.blushPink;
  for (const bx of [256, 384]) {
    ctx.beginPath();
    ctx.ellipse(bx, 330, 22, 10, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Minimal anime nose
  fillStrokePath(ctx, 'M 320 318 L 316 329 L 322 331', null, ink, 3.2);

  drawEyesAndBrows(ctx, emotion, palette.eye_hex, ink, isBlinking);
  drawMouth(ctx, viseme, emotion, ink);
  drawHairFront(ctx, palette.hair_style, hairGrad, palette.hair_hex, ink, swayDeg);

  if (showMangaBadge) {
    if (emotion === 'angry') {
      ctx.save();
      ctx.translate(396, 206);
      fillStrokePath(
        ctx,
        'M 0 18 Q 14 14 18 0 M 36 18 Q 22 14 18 0 M 0 26 Q 14 30 18 44 M 36 26 Q 22 30 18 44',
        null,
        palette.accent_hex,
        6.5
      );
      ctx.restore();
    } else if (emotion === 'sad' || emotion === 'shocked') {
      ctx.save();
      ctx.translate(412, 232);
      fillStrokePath(ctx, 'M 16 0 C 28 18, 32 34, 16 42 C 0 34, 4 18, 16 0 Z', '#7DD3FC', ink, 4.0);
      ctx.restore();
    } else if (emotion === 'excited') {
      ctx.save();
      ctx.translate(414, 186);
      fillStrokePath(ctx, 'M 18 0 L 23 13 L 36 18 L 23 23 L 18 36 L 13 23 L 0 18 L 13 13 Z', palette.accent_hex, ink, 3.0);
      ctx.restore();
    }
  }

  ctx.restore();

  // Foreground articulated arms & held props
  drawArmsAndPose(ctx, pose, palette.outfit_top_hex, palette.skin_hex, palette.accent_hex, ink, popJitter);

  return applyPaperCutFinish(canvas, 15, [4, 6]);
}

/**
 * Primary Character System: Synchronous Canvas2D Paper-Cut Anime Standee on Z=0.
 * Zero async image loading -> 100% immune to Remotion still/render race conditions.
 */
export const Anime2DRig: React.FC<Anime2DRigProps> = ({
  palette,
  pose,
  emotion,
  visemes = [],
  beatStartFrame = 0,
  position = [0, -0.25, KAMISHIBAI_STYLE.depthPlanes.heroZ],
  scale = 1.0,
  flipX = false,
  showMangaBadge = true,
}) => {
  const frame = useCurrentFrame();
  const qFrame = quantizeFrameOnTwos(frame, 24);
  const absFrame = beatStartFrame + qFrame;

  const blinkMod = qFrame % 78;
  const isBlinking = blinkMod === 36 || blinkMod === 38;

  let activeViseme: VisemeCode = 'closed';
  for (const v of visemes) {
    if (absFrame >= v.start_frame && absFrame <= v.end_frame) {
      activeViseme = v.viseme;
      break;
    }
  }

  const popProgress = Math.min(1, qFrame / 8);
  const overshoot = qFrame < 8 ? 1 + Math.exp(-0.45 * qFrame) * Math.sin(qFrame * 0.9) * 0.08 : 1;
  const breatheY = Math.sin(qFrame * 0.14) * 0.025;
  const swayZ = Math.sin(qFrame * 0.16) * 0.018;
  const squashX = (flipX ? -1 : 1) * scale * (0.94 + 0.06 * popProgress) * (2 - overshoot);
  const stretchY = scale * overshoot;

  const texBundle = useMemo(() => {
    const finishedCanvas = renderCharacterCanvasSync(
      palette,
      pose,
      emotion,
      activeViseme,
      isBlinking,
      0,
      showMangaBadge
    );
    return makeCrispCutoutTexture(finishedCanvas);
  }, [palette, pose, emotion, activeViseme, isBlinking, showMangaBadge]);

  useEffect(() => {
    return () => {
      texBundle.texture.dispose();
      texBundle.depthMaterial.dispose();
    };
  }, [texBundle]);

  return (
    <mesh
      position={[position[0], position[1] + breatheY, position[2]]}
      rotation={[0, 0, swayZ]}
      scale={[squashX, stretchY, 1]}
      castShadow
      customDepthMaterial={texBundle.depthMaterial}
    >
      <planeGeometry args={[2.55, 3.35]} />
      <meshStandardMaterial
        map={texBundle.texture}
        transparent
        alphaTest={0.45}
        roughness={0.92}
        metalness={0.0}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
};
