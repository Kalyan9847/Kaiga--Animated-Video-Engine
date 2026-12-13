import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { VisemeCode, VisemeSpan } from '../../types';
import { onTwosFrame, ProsodySample } from './ProsodyHooks';

interface MangaNarratorStampProps {
  brand: BrandKitV3;
  beat: SceneBeatV3;
  prosody: ProsodySample;
  width: number;
  height: number;
}

function activeVisemeAt(visemes: VisemeSpan[] | undefined, absFrame: number, isPause: boolean): VisemeCode {
  if (isPause) return 'closed';
  if (!visemes || visemes.length === 0) return 'aa';
  for (let i = 0; i < visemes.length; i++) {
    if (absFrame >= visemes[i].start_frame && absFrame <= visemes[i].end_frame) {
      return visemes[i].viseme;
    }
  }
  return 'closed';
}

/**
 * Corner Manga Narrator Inset Stamp (User-Requested!):
 * - Compact die-cut manga reaction panel (~13-15% of frame, never obscures diagrams/charts).
 * - Continuously animated: 12fps squash-and-stretch on prosody peaks, natural eye blinks,
 *   viseme-locked mouth shapes, character-specific silhouettes (Ronin / Kitsune / Owl),
 *   and expressive manga emotion cues (spark, sweat, speedlines inside the mini-panel).
 */
export const MangaNarratorStamp: React.FC<MangaNarratorStampProps> = ({
  brand,
  beat,
  prosody,
  width,
  height,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cfg = brand.mascot_stamp;
  if (!cfg.enabled) return null;

  const pal = brand.palette;
  const accent = cfg.accent_override || pal.accent_primary;
  const isVertical = height > width;
  const absFrame = beat.start_frame + frame;
  const qFrame = onTwosFrame(frame, fps);

  const isHookOrTwist = /hook|twist|climax|stress|shock/i.test(beat.role) || beat.stamp_emotion === 'shocked';
  const baseW = isVertical ? Math.round(width * 0.22) : Math.round(width * cfg.size_pct);
  const expandMul = cfg.expand_on_hooks && isHookOrTwist ? 1.14 : 1.0;
  const panelW = Math.round(baseW * expandMul);
  const panelH = Math.round(panelW * 1.12);

  const entrySpr = spring({ frame, fps, config: { damping: 12, stiffness: 165, mass: 0.65 } });
  const bounceY = cfg.voice_reactive ? -(prosody.rms * 6 + prosody.emphasisPulse * 10) : 0;
  const tiltDeg = (isHookOrTwist ? -3.0 : -1.5) + Math.sin(qFrame * 0.14) * 1.2 + prosody.emphasisPulse * 2.2;

  // Natural blink cycle every ~3.2s
  const blinkMod = absFrame % 96;
  const isBlink = blinkMod >= 91 && blinkMod <= 94;
  const viseme = activeVisemeAt(beat.visemes, absFrame, prosody.isPause);
  const headBob = Math.sin(qFrame * 0.24) * (1.2 + prosody.rms * 3.2);

  // Safe corner coordinates clear of caption bar (9:16) and top brand ribbon
  const posStyle: React.CSSProperties = { position: 'absolute', pointerEvents: 'none', zIndex: 25 };
  if (isVertical) {
    // On 9:16 vertical shorts, place stamp cleanly in upper-left/right below header, clear of bottom captions!
    if (cfg.corner === 'bottom_right' || cfg.corner === 'top_right') {
      posStyle.top = 92;
      posStyle.right = 26;
    } else {
      posStyle.top = 92;
      posStyle.left = 26;
    }
  } else {
    if (cfg.corner === 'bottom_right') {
      posStyle.bottom = 66;
      posStyle.right = 36;
    } else if (cfg.corner === 'top_left') {
      posStyle.top = 86;
      posStyle.left = 36;
    } else if (cfg.corner === 'top_right') {
      posStyle.top = 86;
      posStyle.right = 36;
    } else {
      posStyle.bottom = 36;
      posStyle.left = 36;
    }
  }

  const emo = beat.stamp_emotion;
  const eyeScaleY = isBlink ? 0.12 : emo === 'smug' ? 0.72 : emo === 'shocked' ? 1.18 : 1.0;

  return (
    <div
      style={{
        ...posStyle,
        width: panelW,
        height: panelH,
        transform: `translateY(${bounceY}px) rotate(${tiltDeg}deg) scale(${0.86 + 0.14 * entrySpr})`,
        transformOrigin: 'center bottom',
      }}
    >
      {/* Cardboard Thickness Edge + Die-Cut Off-White Rim */}
      <div
        style={{
          width: '100%',
          height: '100%',
          backgroundColor: pal.paper_rim,
          border: `4px solid ${pal.ink_hex}`,
          boxShadow: `6px 7px 0 ${pal.cardboard_edge}`,
          borderRadius: 10,
          overflow: 'hidden',
          position: 'relative',
        }}
      >
        <svg viewBox="0 0 220 245" width="100%" height="100%">
          {/* Manga Panel Halftone Backdrop */}
          <rect width="220" height="245" fill={emo === 'shocked' || emo === 'alert' ? '#FCE7EC' : pal.paper_secondary} />
          <rect width="220" height="245" fill="url(#kaiga-halftone)" opacity="0.7" />

          {/* Internal Reaction Speed Lines on Hooks/Shock */}
          {(emo === 'shocked' || emo === 'alert' || prosody.emphasisPulse > 0.35) &&
            Array.from({ length: 14 }).map((_, i) => {
              const a = (i / 14) * Math.PI * 2;
              return (
                <line
                  key={i}
                  x1={110 + Math.cos(a) * 62}
                  y1={112 + Math.sin(a) * 62}
                  x2={110 + Math.cos(a) * 145}
                  y2={112 + Math.sin(a) * 145}
                  stroke={i % 3 === 0 ? accent : pal.ink_hex}
                  strokeWidth={i % 3 === 0 ? 3 : 1.8}
                  opacity={0.55}
                />
              );
            })}

          {/* Character Bust Group with 12fps Voice-Reactive Bob */}
          <g transform={`translate(0, ${headBob.toFixed(2)})`}>
            {/* Die-Cut Paper Back Rim Halo */}
            <path
              d="M 32 245 L 44 176 Q 110 150 176 176 L 188 245 Z"
              fill={pal.paper_rim}
              stroke={pal.paper_rim}
              strokeWidth="12"
            />
            {/* Coat / Haori / Analyst Jacket */}
            <path
              d="M 34 245 L 48 178 Q 110 154 172 178 L 186 245 Z"
              fill={cfg.character_id === 'kaiga_kitsune_scribe' ? '#1E293B' : '#231F2B'}
              stroke={pal.ink_hex}
              strokeWidth="5"
              strokeLinejoin="round"
            />
            {/* Crisp Lapel / Scarf Accent */}
            <path
              d="M 78 170 L 110 218 L 142 170 L 126 164 L 110 194 L 94 164 Z"
              fill={accent}
              stroke={pal.ink_hex}
              strokeWidth="4"
              strokeLinejoin="round"
            />
            {/* Neck */}
            <path d="M 94 142 L 126 142 L 128 178 L 92 178 Z" fill="#F2D2BC" stroke={pal.ink_hex} strokeWidth="4" />

            {/* Back Hair / Owl Ears */}
            {cfg.character_id === 'kaiga_kitsune_scribe' && (
              <g>
                <polygon points="50,82 32,26 84,54" fill={pal.paper_rim} stroke={pal.ink_hex} strokeWidth="4.5" strokeLinejoin="round" />
                <polygon points="170,82 188,26 136,54" fill={pal.paper_rim} stroke={pal.ink_hex} strokeWidth="4.5" strokeLinejoin="round" />
                <polygon points="52,74 42,38 74,56" fill={accent} />
                <polygon points="168,74 178,38 146,56" fill={accent} />
              </g>
            )}

            {/* Head Silhouette (Sharp Manga Jawline) */}
            <path
              d="M 62 86 C 62 42, 158 42, 158 86 L 154 126 Q 110 164 66 126 Z"
              fill={cfg.character_id === 'kaiga_maker_owl' ? '#EFE8D8' : '#F8DEC9'}
              stroke={pal.ink_hex}
              strokeWidth="5"
              strokeLinejoin="round"
            />
            {/* Cool Cel Shadow under Chin & Hairline */}
            <path d="M 68 122 Q 110 156 152 122 L 148 134 Q 110 162 72 134 Z" fill={pal.cel_shadow_hex} opacity="0.65" />

            {/* Stylized Manga Hair / Analyst Swept Bangs */}
            {cfg.character_id !== 'kaiga_maker_owl' ? (
              <path
                d="M 54 96 C 48 44, 88 22, 114 24 C 148 26, 174 52, 166 98 L 154 78 L 140 94 L 126 68 L 108 98 L 94 72 L 74 96 Z"
                fill={pal.ink_hex}
                stroke={pal.ink_hex}
                strokeWidth="4.5"
                strokeLinejoin="round"
              />
            ) : (
              /* Maker Owl Brow Plumage */
              <path
                d="M 52 72 L 78 48 L 110 64 L 142 48 L 168 72 L 152 84 L 110 72 L 68 84 Z"
                fill="#334155"
                stroke={pal.ink_hex}
                strokeWidth="4.5"
                strokeLinejoin="round"
              />
            )}

            {/* Eyebrows (Emotion Reactive) */}
            <path
              d={emo === 'alert' || emo === 'focused' ? 'M 72 86 L 98 92' : emo === 'shocked' ? 'M 72 80 Q 86 72 98 82' : 'M 72 86 Q 86 80 98 86'}
              fill="none"
              stroke={pal.ink_hex}
              strokeWidth="4.5"
              strokeLinecap="round"
            />
            <path
              d={emo === 'alert' || emo === 'focused' ? 'M 148 86 L 122 92' : emo === 'shocked' ? 'M 148 80 Q 134 72 122 82' : 'M 148 86 Q 134 80 122 86'}
              fill="none"
              stroke={pal.ink_hex}
              strokeWidth="4.5"
              strokeLinecap="round"
            />

            {/* Expressive Manga Eyes */}
            <g transform={`translate(86, 102) scale(1, ${eyeScaleY})`}>
              <ellipse cx="0" cy="0" rx="11" ry="12" fill="#FFFFFF" stroke={pal.ink_hex} strokeWidth="3.5" />
              <circle cx="1" cy="1" r="6" fill={pal.accent_secondary} />
              <circle cx="1" cy="1" r="3" fill={pal.ink_hex} />
              <circle cx="-2.5" cy="-3" r="2.2" fill="#FFFFFF" />
            </g>
            <g transform={`translate(134, 102) scale(1, ${eyeScaleY})`}>
              <ellipse cx="0" cy="0" rx="11" ry="12" fill="#FFFFFF" stroke={pal.ink_hex} strokeWidth="3.5" />
              <circle cx="-1" cy="1" r="6" fill={pal.accent_secondary} />
              <circle cx="-1" cy="1" r="3" fill={pal.ink_hex} />
              <circle cx="-3.5" cy="-3" r="2.2" fill="#FFFFFF" />
            </g>

            {/* Analyst Glasses for Ronin / Owl */}
            {cfg.character_id !== 'kaiga_kitsune_scribe' && (
              <g fill="none" stroke={pal.ink_hex} strokeWidth="3">
                <rect x="69" y="90" width="34" height="24" rx="4" />
                <rect x="117" y="90" width="34" height="24" rx="4" />
                <line x1="103" y1="100" x2="117" y2="100" />
              </g>
            )}

            {/* Minimal Manga Nose */}
            <path d="M 110 110 L 106 121 L 113 122" fill="none" stroke={pal.ink_hex} strokeWidth="3" strokeLinecap="round" />

            {/* Viseme-Locked Mouth */}
            {viseme === 'closed' ? (
              <path
                d={emo === 'smug' || emo === 'warm' ? 'M 98 134 Q 112 141 124 132' : 'M 98 135 L 122 135'}
                fill="none"
                stroke={pal.ink_hex}
                strokeWidth="3.8"
                strokeLinecap="round"
              />
            ) : viseme === 'aa' ? (
              <ellipse cx="110" cy="136" rx="9" ry="7.5" fill="#7F1D1D" stroke={pal.ink_hex} strokeWidth="3.2" />
            ) : viseme === 'oh' || viseme === 'ou' ? (
              <circle cx="110" cy="136" r="5.8" fill="#7F1D1D" stroke={pal.ink_hex} strokeWidth="3.2" />
            ) : (
              <rect x="99" y="132" width="22" height="7" rx="3.5" fill="#FFFFFF" stroke={pal.ink_hex} strokeWidth="3" />
            )}
          </g>

          {/* Top-Right Manga Emotion Stamp Badge */}
          {(emo === 'shocked' || emo === 'alert') && (
            <text x="176" y="46" fontFamily={brand.font_display} fontSize="34" fontWeight="900" fill={accent} stroke={pal.ink_hex} strokeWidth="1.5">
              !?
            </text>
          )}
          {emo === 'curious' && (
            <text x="178" y="46" fontFamily={brand.font_display} fontSize="34" fontWeight="900" fill={pal.accent_secondary} stroke={pal.ink_hex} strokeWidth="1.5">
              ?
            </text>
          )}

          {/* Bottom Stamp Label Strip */}
          <rect x="0" y="217" width="220" height="28" fill={pal.ink_hex} />
          <text
            x="110"
            y="236"
            textAnchor="middle"
            fontFamily={brand.font_mono}
            fontSize="13"
            fontWeight="800"
            fill={pal.paper_rim}
            letterSpacing="1.4"
          >
            {emo.toUpperCase()} · KAIGA
          </text>
        </svg>
      </div>
    </div>
  );
};
