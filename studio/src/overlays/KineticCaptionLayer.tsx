import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { ThemeTokens, WordTimestamp } from '../types';
import { quantizeFrameOnTwos, seededNoise } from '../styles/StyleBible';

interface KineticCaptionLayerProps {
  words: WordTimestamp[];
  beatStartFrame: number;
  theme: ThemeTokens;
  jpSfx?: string;
  topBanner?: string;
}

/**
 * Theme-adaptive captions enforcing effective pixel height >= 56px (video-shotcraft Q11).
 * Manga katakana & speed lines render ONLY when theme.allow_manga_sfx_text === true.
 */
function isLightColor(hex: string): boolean {
  const clean = (hex || '#FFFFFF').replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  const n = parseInt(full, 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return (0.299 * r + 0.587 * g + 0.114 * b) > 140;
}

export const KineticCaptionLayer: React.FC<KineticCaptionLayerProps> = ({
  words,
  beatStartFrame,
  theme,
  jpSfx = '',
  topBanner = '',
}) => {
  const frame = useCurrentFrame();
  const absFrame = beatStartFrame + frame;
  const qFrame = quantizeFrameOnTwos(frame, 24);

  let activeIdx = -1;
  for (let i = 0; i < words.length; i++) {
    if (absFrame >= words[i].start_frame && absFrame <= words[i].end_frame) {
      activeIdx = i;
      break;
    }
    if (absFrame > words[i].end_frame) activeIdx = i;
  }
  if (activeIdx < 0 && words.length > 0) activeIdx = 0;

  const chunkSize = 4;
  const chunkIndex = Math.floor(Math.max(0, activeIdx) / chunkSize);
  const visibleWords = words.slice(chunkIndex * chunkSize, (chunkIndex + 1) * chunkSize);

  const sfxScale = interpolate(frame, [0, 3, 7], [1.6, 0.95, 1.0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const boilX = (seededNoise(qFrame * 3.7) - 0.5) * 2.5;
  const boilY = (seededNoise(qFrame * 9.1) - 0.5) * 2.5;

  const isDarkTheme = isLightColor(theme.ink_hex);
  const isMinimalGlow = theme.caption_style === 'minimal_glow';
  const isChalk = theme.caption_style === 'chalk_hand';
  const useDarkBox = isMinimalGlow || isChalk || isDarkTheme;
  const boxBg = useDarkBox
    ? 'rgba(15, 23, 42, 0.92)'
    : 'rgba(255, 255, 255, 0.95)';
  const boxText = useDarkBox ? '#F8FAFC' : theme.ink_hex;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {topBanner && (
        <div
          style={{
            position: 'absolute',
            top: 54,
            left: '50%',
            transform: 'translateX(-50%)',
            backgroundColor: theme.surface_hex,
            border: `${Math.max(2, Math.round(theme.outline_px))}px solid ${theme.ink_hex}`,
            boxShadow: `6px 6px 0px ${theme.ink_hex}`,
            padding: '10px 26px',
            borderRadius: 10,
            maxWidth: '88%',
          }}
        >
          <span
            style={{
              fontFamily: theme.font_display,
              fontSize: 38,
              fontWeight: 900,
              letterSpacing: 1,
              color: theme.ink_hex,
              textTransform: 'uppercase',
              whiteSpace: 'nowrap',
            }}
          >
            {topBanner}
          </span>
        </div>
      )}

      {theme.allow_manga_sfx_text && jpSfx && frame < 26 && (
        <div
          style={{
            position: 'absolute',
            top: 195,
            right: 52,
            transform: `translate(${boilX}px, ${boilY}px) rotate(-10deg) scale(${sfxScale})`,
          }}
        >
          <div
            style={{
              fontFamily: '"Yu Gothic", "Meiryo", sans-serif',
              fontSize: 74,
              fontWeight: 900,
              color: theme.accent_primary,
              WebkitTextStroke: `4px ${theme.ink_hex}`,
              textShadow: `5px 5px 0 ${theme.ink_hex}`,
              lineHeight: 1.0,
            }}
          >
            {jpSfx}
          </div>
        </div>
      )}

      {visibleWords.length > 0 && (
        <div
          style={{
            position: 'absolute',
            bottom: 165,
            left: '50%',
            transform: 'translateX(-50%)',
            width: '88%',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            alignItems: 'center',
            gap: '10px 24px',
            backgroundColor: boxBg,
            border: isMinimalGlow
              ? `2px solid ${theme.accent_primary}`
              : `${Math.max(2, Math.round(theme.outline_px))}px solid ${theme.ink_hex}`,
            boxShadow: isMinimalGlow
              ? `0 10px 30px rgba(0,0,0,0.45)`
              : `7px 7px 0px ${theme.ink_hex}`,
            borderRadius: theme.caption_style === 'editorial_bar' ? 14 : 10,
            padding: '16px 26px',
          }}
        >
          {visibleWords.map((w, idx) => {
            const isActive = absFrame >= w.start_frame && absFrame <= w.end_frame;
            const isSpoken = absFrame >= w.start_frame;
            const isImpact = Boolean(w.is_impact);
            const popScale = isActive ? (isImpact ? 1.08 : 1.04) : 1.0;

            return (
              <span
                key={`${chunkIndex}-${idx}`}
                style={{
                  fontFamily: theme.font_display,
                  fontSize: isImpact ? 56 : 52,
                  fontWeight: 900,
                  lineHeight: 1.14,
                  letterSpacing: 0.4,
                  padding: '0 4px',
                  margin: isActive ? '0 4px' : '0 1px',
                  color: isActive || isImpact
                    ? theme.accent_primary
                    : isSpoken
                      ? boxText
                      : useDarkBox
                        ? '#94A3B8'
                        : '#6B7280',
                  transform: `scale(${popScale})`,
                  transformOrigin: 'center center',
                  display: 'inline-block',
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      )}
    </AbsoluteFill>
  );
};
