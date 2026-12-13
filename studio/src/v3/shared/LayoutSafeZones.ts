import { BrandKitV3 } from '../types_v3';

export interface SafeStageRect {
  isVertical: boolean;
  top: number;
  bottom: number;
  left: number;
  right: number;
  contentW: number;
  contentH: number;
}

/**
 * Computes responsive content safe area clear of the top brand ribbon,
 * corner Manga Narrator Inset Stamp, source citation badge, and vertical captions.
 */
export function getSafeStageRect(
  width: number,
  height: number,
  brand: BrandKitV3,
  showCaptions: boolean,
): SafeStageRect {
  const isVertical = height > width;
  const stampEnabled = brand.mascot_stamp?.enabled;

  if (isVertical) {
    // Clear of even 1.14x expanded top-left Manga Narrator Stamp (top 92 + ~306px height)
    const top = stampEnabled ? 415 : 108;
    const bottom = showCaptions ? 335 : 95;
    const left = 44;
    const right = 44;
    return {
      isVertical,
      top,
      bottom,
      left,
      right,
      contentW: Math.max(200, width - left - right),
      contentH: Math.max(200, height - top - bottom),
    };
  }

  const top = 92;
  const bottom = showCaptions ? 140 : 72;
  const left = stampEnabled && brand.mascot_stamp.corner === 'bottom_left' ? 320 : 64;
  const right = stampEnabled && brand.mascot_stamp.corner === 'bottom_right' ? 320 : 64;
  return {
    isVertical,
    top,
    bottom,
    left,
    right,
    contentW: Math.max(400, width - left - right),
    contentH: Math.max(300, height - top - bottom),
  };
}
