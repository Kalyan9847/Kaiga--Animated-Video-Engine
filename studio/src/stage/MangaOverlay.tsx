import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { WordTimestamp } from '../types';
import { KAMISHIBAI_STYLE, quantizeFrameOnTwos, seededNoise } from '../styles/StyleBible';

interface MangaOverlayProps {
  words: WordTimestamp[];
  beatStartFrame: number;
  accentHex?: string;
  jpSfx?: string;
  jpSfxTop?: number;
  topBanner?: string;
}

export const MangaOverlay: React.FC<MangaOverlayProps> = ({
  words,
  beatStartFrame,
  accentHex = KAMISHIBAI_STYLE.defaultAccent,
  jpSfx = '',
  jpSfxTop = 215,
  topBanner = '',
}) => {
  const frame = useCurrentFrame();
  const absFrame = beatStartFrame + frame;
  const qFrame = quantizeFrameOnTwos(frame, 24);

  let activeWordIdx = -1;
  for (let i = 0; i < words.length; i++) {
    if (absFrame >= words[i].start_frame && absFrame <= words[i].end_frame) {
      activeWordIdx = i;
      break;
    }
    if (absFrame > words[i].end_frame) {
      activeWordIdx = i;
    }
  }
  if (activeWordIdx < 0 && words.length > 0) activeWordIdx = 0;

  const chunkSize = 4;
  const chunkIndex = Math.floor(Math.max(0, activeWordIdx) / chunkSize);
  const visibleWords = words.slice(chunkIndex * chunkSize, (chunkIndex + 1) * chunkSize);

  const sfxScale = interpolate(frame, [0, 3, 7], [1.75, 0.94, 1.0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const boilX = (seededNoise(qFrame * 3.7) - 0.5) * 3.0;
  const boilY = (seededNoise(qFrame * 9.1) - 0.5) * 3.0;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {topBanner && (
        <div
          style={{
            position: 'absolute',
            top: 72,
            left: '50%',
            transform: 'translateX(-50%) rotate(-1.5deg)',
            backgroundColor: KAMISHIBAI_STYLE.paperRim,
            border: `5px solid ${KAMISHIBAI_STYLE.inkColor}`,
            boxShadow: `7px 7px 0px ${KAMISHIBAI_STYLE.inkColor}`,
            padding: '12px 30px',
            borderRadius: 6,
            maxWidth: '86%',
          }}
        >
          <span
            style={{
              fontFamily: KAMISHIBAI_STYLE.typography.displayFamily,
              fontSize: 42,
              fontWeight: 900,
              letterSpacing: 1.2,
              color: KAMISHIBAI_STYLE.inkColor,
              textTransform: 'uppercase',
              whiteSpace: 'nowrap',
            }}
          >
            {topBanner}
          </span>
        </div>
      )}

      {jpSfx && frame < 28 && (
        <div
          style={{
            position: 'absolute',
            top: jpSfxTop,
            right: 58,
            transform: `translate(${boilX}px, ${boilY}px) rotate(-10deg) scale(${sfxScale})`,
            transformOrigin: 'center center',
          }}
        >
          <div
            style={{
              fontFamily: KAMISHIBAI_STYLE.typography.jpSfxFamily,
              fontSize: 80,
              fontWeight: 900,
              color: accentHex,
              WebkitTextStroke: `5px ${KAMISHIBAI_STYLE.inkColor}`,
              textShadow: `4px 4px 0 ${KAMISHIBAI_STYLE.paperRim}, 8px 8px 0 ${KAMISHIBAI_STYLE.inkColor}`,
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
            bottom: 170,
            left: '50%',
            transform: 'translateX(-50%)',
            width: '88%',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            alignItems: 'center',
            gap: '14px 22px',
            backgroundColor: 'rgba(252, 251, 247, 0.95)',
            border: `5px solid ${KAMISHIBAI_STYLE.inkColor}`,
            boxShadow: `8px 8px 0px ${KAMISHIBAI_STYLE.inkColor}`,
            borderRadius: 12,
            padding: '18px 26px',
          }}
        >
          {visibleWords.map((w, idx) => {
            const isActive = absFrame >= w.start_frame && absFrame <= w.end_frame;
            const isSpoken = absFrame >= w.start_frame;
            const isImpact = Boolean(w.is_impact);
            const popScale = isActive ? (isImpact ? 1.15 : 1.07) : 1.0;

            return (
              <span
                key={`${chunkIndex}-${idx}`}
                style={{
                  fontFamily: KAMISHIBAI_STYLE.typography.captionFamily,
                  fontSize: isImpact ? 52 : 46,
                  fontWeight: 900,
                  lineHeight: 1.15,
                  letterSpacing: 0.6,
                  margin: isActive ? '0 8px' : '0 2px',
                  textTransform: 'uppercase',
                  color: isActive || isImpact
                    ? accentHex
                    : isSpoken
                      ? KAMISHIBAI_STYLE.inkColor
                      : '#7B7686',
                  transform: `scale(${popScale})`,
                  transformOrigin: 'center center',
                  display: 'inline-block',
                  textShadow: isActive ? `2px 2px 0 ${KAMISHIBAI_STYLE.inkColor}` : 'none',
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
