import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { BrandKitV3, DataProvenanceV3, SceneBeatV3 } from '../types_v3';
import { computeCameraTransform, onTwosFrame, ProsodySample } from './ProsodyHooks';
import { seededNoise } from '../../styles/StyleBible';

export interface PaperSurfaceProps {
  brand: BrandKitV3;
  beat: SceneBeatV3;
  prosody: ProsodySample;
  width: number;
  height: number;
  citation?: DataProvenanceV3 | null;
  children: React.ReactNode;
}

/**
 * Authentic Neo-Kamishibai 2.5D Papercraft Shadowbox Theater wrapper:
 *  - Preserves your Kozo archival paper (#F6F3EB), die-cut rims (#FCFBF7), cardboard bevels (#C9C0AE),
 *    sumi ink (#1B1620), cool cel shadow (#C6C3D4), and spot vermilion (#FF003C).
 *  - Adds continuous multiplane parallax drift, Ben-Day halftone depth, origami/slash transitions,
 *    a chapter progress ribbon, verified source citation stamp, and subtle live prosody rail.
 */
export const PaperSurface: React.FC<PaperSurfaceProps> = ({
  brand,
  beat,
  prosody,
  width,
  height,
  citation,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;
  const isVertical = height > width;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);
  const qFrame = pal.ink_boil_on_twos ? onTwosFrame(frame, fps) : frame;
  const cam = computeCameraTransform(beat.camera_move, frame, dur, prosody);

  // Entry transition physics (continuous dynamic movement)
  const transSpring = spring({ frame, fps, config: { damping: 16, stiffness: 140, mass: 0.7 } });
  let entryTransform = 'none';
  let entryOpacity = 1;
  if (beat.transition_in === 'paper_fold' && frame < 14) {
    const foldDeg = interpolate(transSpring, [0, 1], [-22, 0]);
    const scaleX = interpolate(transSpring, [0, 1], [0.86, 1]);
    entryTransform = `perspective(1600px) rotateY(${foldDeg}deg) scale(${scaleX})`;
    entryOpacity = interpolate(frame, [0, 4], [0.25, 1], { extrapolateRight: 'clamp' });
  } else if (beat.transition_in === 'panel_slide' && frame < 12) {
    const dx = interpolate(transSpring, [0, 1], [isVertical ? 80 : 120, 0]);
    entryTransform = `translateX(${dx}px)`;
  } else if (beat.transition_in === 'ink_wipe' && frame < 10) {
    const dy = interpolate(frame, [0, 9], [48, 0], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) });
    entryTransform = `translateY(${dy}px)`;
  }

  // Multiplane parallax layers driven by camera & prosody
  const bgDriftX = Math.sin(frame * 0.025) * 14 + cam.tx * 0.28;
  const bgDriftY = Math.cos(frame * 0.021) * 10 + cam.ty * 0.28;
  const midDriftX = Math.cos(frame * 0.032) * 10 + cam.tx * 0.62;
  const midDriftY = Math.sin(frame * 0.028) * 8 + cam.ty * 0.62;

  // Slash transition ribbon across first 9 frames
  const showSlash = beat.transition_in === 'manga_slash' && frame < 9;
  const slashProg = showSlash ? frame / 8 : 0;

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        backgroundColor: pal.paper_bg,
        color: pal.ink_hex,
        fontFamily: brand.font_body,
        overflow: 'hidden',
        userSelect: 'none',
      }}
    >
      {/* Shared SVG Filters & Manga Screentone Patterns */}
      <svg width="0" height="0" style={{ position: 'absolute' }}>
        <defs>
          <pattern id="kaiga-halftone" width="12" height="12" patternUnits="userSpaceOnUse">
            <circle cx="3" cy="3" r="1.4" fill={pal.ink_hex} opacity={pal.halftone_opacity} />
            <circle cx="9" cy="9" r="1.4" fill={pal.ink_hex} opacity={pal.halftone_opacity * 0.8} />
          </pattern>
          <pattern id="kaiga-grid" width="44" height="44" patternUnits="userSpaceOnUse">
            <path d="M 44 0 L 0 0 0 44" fill="none" stroke={pal.cardboard_edge} strokeWidth="1.2" opacity="0.55" />
          </pattern>
          <filter id="kaiga-paper-shadow" x="-15%" y="-15%" width="140%" height="140%">
            <feDropShadow dx="4" dy="7" stdDeviation="3.5" floodColor={pal.ink_hex} floodOpacity="0.18" />
          </filter>
        </defs>
      </svg>

      {/* Plane 1: Kozo Paper Grain + Architectural Ink Grid */}
      <div
        style={{
          position: 'absolute',
          inset: -60,
          backgroundColor: pal.paper_bg,
          backgroundImage: `radial-gradient(circle at 22% 18%, ${pal.paper_rim} 0%, transparent 55%), radial-gradient(circle at 80% 84%, ${pal.paper_secondary} 0%, transparent 60%)`,
          transform: `translate(${bgDriftX}px, ${bgDriftY}px)`,
        }}
      >
        <svg width="100%" height="100%" style={{ opacity: 0.72 }}>
          <rect width="100%" height="100%" fill="url(#kaiga-grid)" />
        </svg>
      </div>

      {/* Plane 2: Floating Layered Cut-Paper Diorama Sheets (Parallax Depth!) */}
      <div
        style={{
          position: 'absolute',
          inset: -30,
          pointerEvents: 'none',
          transform: `translate(${midDriftX}px, ${midDriftY}px)`,
        }}
      >
        {/* Left layered cardstock wing */}
        <div
          style={{
            position: 'absolute',
            left: isVertical ? -40 : 28,
            top: isVertical ? 140 : 120,
            width: isVertical ? 140 : 260,
            height: isVertical ? 420 : 580,
            backgroundColor: pal.paper_secondary,
            border: `3px solid ${pal.ink_hex}`,
            boxShadow: `8px 10px 0 ${pal.cardboard_edge}`,
            borderRadius: 6,
            transform: `rotate(${-2.2 + Math.sin(qFrame * 0.06) * 0.4}deg)`,
            opacity: 0.45,
          }}
        />
        {/* Right halftone cardstock flap */}
        <div
          style={{
            position: 'absolute',
            right: isVertical ? -35 : 36,
            bottom: isVertical ? 220 : 110,
            width: isVertical ? 150 : 280,
            height: isVertical ? 360 : 480,
            backgroundColor: pal.paper_rim,
            border: `3px solid ${pal.ink_hex}`,
            boxShadow: `-6px 10px 0 ${pal.cardboard_edge}`,
            borderRadius: 6,
            transform: `rotate(${1.8 + Math.cos(qFrame * 0.05) * 0.35}deg)`,
            opacity: 0.55,
          }}
        >
          <svg width="100%" height="100%">
            <rect width="100%" height="100%" fill="url(#kaiga-halftone)" />
          </svg>
        </div>
      </div>

      {/* Plane 2b: Peripheral 12fps Boiling Manga Speed Lines (behind foreground cards, never crosses UI text) */}
      {(beat.stamp_emotion === 'shocked' || beat.stamp_emotion === 'alert' || prosody.emphasisPulse > 0.55) && (
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ position: 'absolute', inset: 0, opacity: 0.25, pointerEvents: 'none' }}>
          {Array.from({ length: 28 }).map((_, i) => {
            const a = (i / 28) * Math.PI * 2 + (seededNoise(qFrame * 11 + i) - 0.5) * 0.05;
            const cx = width * 0.52;
            const cy = height * 0.5;
            const r0 = Math.min(width, height) * 0.44;
            const r1 = Math.max(width, height) * 0.86;
            return (
              <line
                key={i}
                x1={cx + Math.cos(a) * r0}
                y1={cy + Math.sin(a) * r0}
                x2={cx + Math.cos(a) * r1}
                y2={cy + Math.sin(a) * r1}
                stroke={i % 5 === 0 ? pal.accent_primary : pal.ink_hex}
                strokeWidth={2 + seededNoise(qFrame * 5 + i) * 3.5}
              />
            );
          })}
        </svg>
      )}

      {/* Plane 3: Active Multiplane Camera Stage + Entry Origami/Slide Transform */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          opacity: entryOpacity,
          transform: `${entryTransform === 'none' ? '' : entryTransform} translate(${cam.tx}px, ${cam.ty}px) scale(${cam.scale}) rotate(${cam.rotDeg}deg)`,
          transformOrigin: '50% 50%',
        }}
      >
        {children}
      </div>

      {/* Plane 4: Persistent Neo-Kamishibai Theater Frame & Brand Top Bar */}
      <div
        style={{
          position: 'absolute',
          inset: isVertical ? 14 : 18,
          border: `4px solid ${pal.ink_hex}`,
          boxShadow: `inset 0 0 0 3px ${pal.paper_rim}`,
          borderRadius: 6,
          pointerEvents: 'none',
        }}
      />

      {/* Top Editorial Chapter & Brand Strip */}
      <div
        style={{
          position: 'absolute',
          top: isVertical ? 26 : 30,
          left: isVertical ? 28 : 38,
          right: isVertical ? 28 : 38,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            backgroundColor: pal.paper_rim,
            border: `3px solid ${pal.ink_hex}`,
            boxShadow: `4px 4px 0 ${pal.cardboard_edge}`,
            padding: isVertical ? '5px 12px' : '6px 16px',
            borderRadius: 4,
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: '50%',
              backgroundColor: pal.accent_primary,
              transform: `scale(${1 + prosody.emphasisPulse * 0.45})`,
            }}
          />
          <span style={{ fontFamily: brand.font_display, fontSize: isVertical ? 16 : 18, fontWeight: 900, letterSpacing: 1 }}>
            {brand.logo_text}
          </span>
          <span style={{ opacity: 0.4 }}>|</span>
          <span style={{ fontSize: isVertical ? 14 : 16, fontWeight: 700, textTransform: 'uppercase', letterSpacing: 0.8 }}>
            {beat.chapter_title}
          </span>
        </div>

        {/* Live Vocal Telemetry Rail (subtle audio-reactive bars in upper right) */}
        {brand.show_prosody_rail && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 4,
              backgroundColor: pal.paper_rim,
              border: `3px solid ${pal.ink_hex}`,
              boxShadow: `4px 4px 0 ${pal.cardboard_edge}`,
              padding: '6px 12px',
              borderRadius: 4,
            }}
          >
            <span style={{ fontFamily: brand.font_mono, fontSize: 12, fontWeight: 800, marginRight: 4, opacity: 0.7 }}>
              VOICE
            </span>
            {Array.from({ length: 8 }).map((_, i) => {
              const lvl = Math.max(0.18, Math.min(1, prosody.rms * (0.65 + (i % 3) * 0.25) + prosody.onset * 0.35));
              const h = Math.round(4 + lvl * 16);
              return (
                <div
                  key={i}
                  style={{
                    width: 4,
                    height: h,
                    borderRadius: 2,
                    backgroundColor: prosody.emphasisPulse > 0.3 && i > 4 ? pal.accent_primary : pal.ink_hex,
                  }}
                />
              );
            })}
          </div>
        )}
      </div>

      {/* Bottom Right Copyright-Safe Source Citation Stamp */}
      {citation && (
        <div
          style={{
            position: 'absolute',
            bottom: isVertical ? 28 : 30,
            right: isVertical ? 28 : 38,
            backgroundColor: pal.paper_rim,
            border: `2.5px solid ${pal.ink_hex}`,
            boxShadow: `3px 3px 0 ${pal.cardboard_edge}`,
            padding: '4px 12px',
            borderRadius: 4,
            fontFamily: brand.font_mono,
            fontSize: isVertical ? 12 : 14,
            fontWeight: 700,
            pointerEvents: 'none',
          }}
        >
          SOURCE: {citation.citation_label}
        </div>
      )}

      {/* Manga Diagonal Cut-Paper Slash Wipe */}
      {showSlash && (
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
          <polygon
            points={`0,${height * (0.72 - slashProg * 0.35)} ${width},${height * (0.28 - slashProg * 0.35)} ${width},${height * (0.34 - slashProg * 0.35)} 0,${height * (0.78 - slashProg * 0.35)}`}
            fill={pal.accent_primary}
            opacity={1 - slashProg * 0.85}
          />
        </svg>
      )}
    </div>
  );
};
