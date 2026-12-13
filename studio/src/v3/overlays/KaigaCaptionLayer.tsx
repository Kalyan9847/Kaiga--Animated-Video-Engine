import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { onTwosFrame, ProsodySample } from '../shared/ProsodyHooks';
import { seededNoise } from '../../styles/StyleBible';

interface KaigaCaptionLayerProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  width: number;
  height: number;
  forceShow?: boolean;
}

export const KaigaCaptionLayer: React.FC<KaigaCaptionLayerProps> = ({
  beat,
  brand,
  prosody,
  width,
  height,
  forceShow = false,
}) => {
  const frame = useCurrentFrame();
  const pal = brand.palette;
  const isVertical = height > width;
  const absFrame = beat.start_frame + frame;
  const qFrame = onTwosFrame(frame, 30);

  const words = beat.words || [];
  let activeIdx = -1;
  for (let i = 0; i < words.length; i++) {
    if (absFrame >= words[i].start_frame && absFrame <= words[i].end_frame) {
      activeIdx = i;
      break;
    }
    if (absFrame > words[i].end_frame) activeIdx = i;
  }
  if (activeIdx < 0 && words.length > 0) activeIdx = 0;

  const chunkSize = isVertical ? 4 : 7;
  const chunkIdx = Math.floor(Math.max(0, activeIdx) / chunkSize);
  const visibleWords = words.slice(chunkIdx * chunkSize, (chunkIdx + 1) * chunkSize);

  const showJp = pal.allow_jp_sfx_stamps && Boolean(beat.jp_sfx) && frame < 36;
  const sfxScale = interpolate(frame, [0, 4, 9], [1.55, 0.94, 1.0], { extrapolateRight: 'clamp' });
  const boilX = (seededNoise(qFrame * 3.1) - 0.5) * 2.5;
  const boilY = (seededNoise(qFrame * 7.3) - 0.5) * 2.5;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none', zIndex: 30 }}>
      {/* Contextual Japanese Manga Sound Stamp (top-right, clear of header & content) */}
      {showJp && (
        <div
          style={{
            position: 'absolute',
            top: isVertical ? 96 : 86,
            right: 42,
            transform: `translate(${boilX}px, ${boilY}px) rotate(-8deg) scale(${sfxScale})`,
          }}
        >
          <div
            style={{
              fontFamily: brand.font_jp_sfx,
              fontSize: isVertical ? 54 : 58,
              fontWeight: 900,
              color: pal.accent_primary,
              WebkitTextStroke: `3px ${pal.ink_hex}`,
              textShadow: `4px 4px 0 ${pal.cardboard_edge}`,
              lineHeight: 1.0,
            }}
          >
            {beat.jp_sfx}
          </div>
        </div>
      )}

      {/* Clean Die-Cut Paper Captions (always on in 9:16; optional in 16:9) */}
      {forceShow && visibleWords.length > 0 && (
        <div
          style={{
            position: 'absolute',
            bottom: isVertical ? 148 : 44,
            left: '50%',
            transform: 'translateX(-50%)',
            maxWidth: isVertical ? '88%' : '62%',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: isVertical ? '8px 16px' : '6px 14px',
            backgroundColor: pal.paper_rim,
            border: `4px solid ${pal.ink_hex}`,
            boxShadow: `6px 6px 0 ${pal.cardboard_edge}`,
            borderRadius: 8,
            padding: isVertical ? '14px 24px' : '10px 22px',
          }}
        >
          {visibleWords.map((w, idx) => {
            const isActive = absFrame >= w.start_frame && absFrame <= w.end_frame;
            const isSpoken = absFrame >= w.start_frame;
            const isImp = Boolean(w.is_impact);
            return (
              <span
                key={`${chunkIdx}-${idx}`}
                style={{
                  fontFamily: brand.font_display,
                  fontSize: isVertical ? (isImp ? 48 : 44) : isImp ? 34 : 30,
                  fontWeight: 900,
                  color: isActive || isImp ? pal.accent_primary : isSpoken ? pal.ink_hex : '#6B7280',
                  transform: `scale(${isActive ? 1.07 : 1.0})`,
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
