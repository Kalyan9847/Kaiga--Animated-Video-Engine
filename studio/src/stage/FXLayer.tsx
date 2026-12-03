import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { EmotionType } from '../types';
import { KAMISHIBAI_STYLE, quantizeFrameOnTwos, seededNoise } from '../styles/StyleBible';

interface FXLayerProps {
  accentHex?: string;
  emotion: EmotionType;
  transitionWhip?: boolean;
  slashArc?: boolean;
  impactFlash?: boolean;
  impactFrameOffset?: number;
  forceSpeedLines?: boolean;
}

/**
 * 2.5D Manga Screen FX Layer:
 *  - Radial Zoom-Blur Whip Streaks (first 5 frames on beat cut, AKA_ANIMATES)
 *  - White Curved Slash Smear Arc (5-frame katana slash sweep, HOWCOW uuu)
 *  - Clean 2-Frame Peripheral Manga Impact Burst (no neon rainbow inversion!)
 *  - 12fps Boiling Peripheral Manga Speed Lines
 */
export const FXLayer: React.FC<FXLayerProps> = ({
  accentHex = KAMISHIBAI_STYLE.defaultAccent,
  emotion,
  transitionWhip = false,
  slashArc = false,
  impactFlash = false,
  impactFrameOffset = -1,
  forceSpeedLines = false,
}) => {
  const frame = useCurrentFrame();
  const qFrame = quantizeFrameOnTwos(frame, 24);

  const showSpeedLines =
    forceSpeedLines || emotion === 'angry' || emotion === 'shocked' || emotion === 'excited';

  const whipActive = transitionWhip && frame < 6;
  const whipOpacity = whipActive
    ? interpolate(frame, [0, 1, 5], [0.85, 0.58, 0.0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 0;

  const slashStart = impactFrameOffset > 2 ? Math.max(0, impactFrameOffset - 1) : 2;
  const slashLocal = frame - slashStart;
  const slashActive = slashArc && slashLocal >= 0 && slashLocal < 6;
  const slashProgress = slashActive ? slashLocal / 5 : 0;

  const flashActive =
    impactFlash &&
    impactFrameOffset >= 0 &&
    frame >= impactFrameOffset &&
    frame < impactFrameOffset + 2;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
      {/* 12fps Boiling Peripheral Manga Speed Lines */}
      {showSpeedLines && (
        <svg
          width="1080"
          height="1920"
          viewBox="0 0 1080 1920"
          style={{ position: 'absolute', inset: 0, opacity: emotion === 'shocked' ? 0.42 : 0.28 }}
        >
          {Array.from({ length: 30 }).map((_, i) => {
            const angle = (i / 30) * Math.PI * 2 + (seededNoise(qFrame * 13 + i) - 0.5) * 0.06;
            const innerR = 470 + seededNoise(qFrame * 7 + i * 3) * 180;
            const outerR = 1280;
            const x1 = 540 + Math.cos(angle) * innerR;
            const y1 = 880 + Math.sin(angle) * innerR;
            const x2 = 540 + Math.cos(angle) * outerR;
            const y2 = 880 + Math.sin(angle) * outerR;
            const sw = 2.0 + seededNoise(qFrame * 5 + i * 11) * 4.5;
            return (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={i % 6 === 0 ? accentHex : KAMISHIBAI_STYLE.inkColor}
                strokeWidth={sw}
                strokeLinecap="round"
              />
            );
          })}
        </svg>
      )}

      {/* Radial Whip-Pan Zoom Streaks */}
      {whipActive && (
        <div
          style={{
            position: 'absolute',
            inset: -80,
            opacity: whipOpacity,
            transform: `scale(${1.14 - frame * 0.025})`,
            background: `repeating-conic-gradient(from ${frame * 7}deg at 50% 48%, rgba(27,22,32,0.16) 0deg 1.5deg, transparent 1.5deg 10deg)`,
          }}
        />
      )}

      {/* HOWCOW-Style White Curved Slash Smear Arc */}
      {slashActive && (
        <svg
          width="1080"
          height="1920"
          viewBox="0 0 1080 1920"
          style={{ position: 'absolute', inset: 0 }}
        >
          <defs>
            <linearGradient id="slashGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={accentHex} stopOpacity="0.95" />
              <stop offset="45%" stopColor="#FFFFFF" stopOpacity="1" />
              <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.95" />
            </linearGradient>
          </defs>
          <g
            opacity={1 - slashProgress * 0.6}
            transform={`translate(${-40 + slashProgress * 70}, ${-60 + slashProgress * 50}) scale(${0.92 + slashProgress * 0.16})`}
          >
            <path
              d="M 80 1160 Q 510 520 1010 390 Q 590 670 155 1235 Z"
              fill={KAMISHIBAI_STYLE.inkColor}
              opacity={0.78}
            />
            <path
              d="M 95 1145 Q 520 510 1020 375 Q 585 655 148 1218 Z"
              fill={accentHex}
              opacity={0.92}
            />
            <path
              d="M 110 1125 Q 530 500 1025 365 Q 585 635 140 1195 Z"
              fill="url(#slashGrad)"
            />
          </g>
        </svg>
      )}

      {/* Clean 2-Frame Peripheral Manga Impact Flash (never obscures center character!) */}
      {flashActive && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 48%, rgba(255,255,255,0.22) 0%, rgba(255,255,255,0.0) 44%, rgba(27,22,32,0.52) 100%)`,
          }}
        >
          <svg width="1080" height="1920" viewBox="0 0 1080 1920">
            {Array.from({ length: 24 }).map((_, i) => {
              const a = (i / 24) * Math.PI * 2;
              const rx = 500;
              const ry = 760;
              const outer = 1320;
              return (
                <polygon
                  key={i}
                  points={`${540 + Math.cos(a) * rx},${880 + Math.sin(a) * ry} ${540 + Math.cos(a - 0.032) * outer},${880 + Math.sin(a - 0.032) * outer} ${540 + Math.cos(a + 0.032) * outer},${880 + Math.sin(a + 0.032) * outer}`}
                  fill={i % 3 === 0 ? accentHex : KAMISHIBAI_STYLE.inkColor}
                  opacity={0.78}
                />
              );
            })}
          </svg>
        </AbsoluteFill>
      )}

      {/* Kamishibai Paper Theater Border Frame */}
      <div
        style={{
          position: 'absolute',
          inset: 14,
          border: `5px solid ${KAMISHIBAI_STYLE.inkColor}`,
          boxShadow: 'inset 0 0 0 3px rgba(252,251,247,0.75)',
          borderRadius: 6,
        }}
      />
    </AbsoluteFill>
  );
};
