import React, { useMemo } from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import * as THREE from 'three';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';
import { getPaperGrainCanvas } from '../../utils/paperFinish';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

/**
 * Custom GLSL Cardstock Thickness + Ben-Day Halftone Shadow Shader Material
 * Simulates physical die-cut off-white paper edges and screen-space halftone dots on 3D paper monoliths.
 */
function createPapercraftShaderMaterial(faceHex: string, edgeHex: string, inkHex: string, halftoneStrength: number) {
  return new THREE.ShaderMaterial({
    uniforms: {
      uFaceColor: { value: new THREE.Color(faceHex) },
      uEdgeColor: { value: new THREE.Color(edgeHex) },
      uInkColor: { value: new THREE.Color(inkHex) },
      uLightDir: { value: new THREE.Vector3(0.45, 0.78, 0.42).normalize() },
      uHalftone: { value: halftoneStrength },
    },
    vertexShader: `
      varying vec3 vNormal;
      void main() {
        vNormal = normalize(normalMatrix * normal);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uFaceColor;
      uniform vec3 uEdgeColor;
      uniform vec3 uInkColor;
      uniform vec3 uLightDir;
      uniform float uHalftone;
      varying vec3 vNormal;

      void main() {
        float ndotl = clamp(dot(normalize(vNormal), uLightDir), 0.0, 1.0);
        // Detect vertical side faces vs top/front face to render cardboard core bevel tint
        float sideEdge = 1.0 - abs(vNormal.y);
        vec3 baseCol = mix(uFaceColor, uEdgeColor, smoothstep(0.55, 0.92, sideEdge) * 0.45);
        // Step-quantized 2-tone anime cel shading + Ben-Day halftone dots in shadow band
        float shadowBand = step(0.45, ndotl);
        vec2 grid = fract(gl_FragCoord.xy / 7.5) - 0.5;
        float dotMask = step(length(grid), 0.25);
        float shadeMix = mix(1.0 - (0.28 + uHalftone * dotMask), 1.0, shadowBand);
        vec3 col = mix(uInkColor * 0.28 + baseCol * 0.72, baseCol, shadeMix);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

const PapercraftDioramaBlocks: React.FC<{
  pillars: Array<{ label: string; heightRatio: number; hot?: boolean }>;
  brand: BrandKitV3;
  prosody: ProsodySample;
  durationFrames: number;
}> = ({ pillars, brand, prosody, durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;

  const paperTex = useMemo(() => {
    const tex = new THREE.CanvasTexture(getPaperGrainCanvas(256));
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(4, 4);
    tex.needsUpdate = true;
    return tex;
  }, []);

  const normalMat = useMemo(
    () => createPapercraftShaderMaterial(pal.paper_rim, pal.cardboard_edge, pal.ink_hex, pal.halftone_opacity),
    [pal.paper_rim, pal.cardboard_edge, pal.ink_hex, pal.halftone_opacity],
  );
  const hotMat = useMemo(
    () => createPapercraftShaderMaterial(pal.accent_primary, pal.paper_rim, pal.ink_hex, pal.halftone_opacity * 1.2),
    [pal.accent_primary, pal.paper_rim, pal.ink_hex, pal.halftone_opacity],
  );
  const blueMat = useMemo(
    () => createPapercraftShaderMaterial(pal.accent_secondary, pal.paper_rim, pal.ink_hex, pal.halftone_opacity),
    [pal.accent_secondary, pal.paper_rim, pal.ink_hex, pal.halftone_opacity],
  );

  const yaw = interpolate(frame, [0, durationFrames], [-0.36, 0.36], { extrapolateRight: 'clamp' }) + prosody.rms * 0.04;

  return (
    <group rotation={[0.14, yaw, 0]}>
      <color attach="background" args={[pal.paper_bg]} />
      <ambientLight intensity={0.9} />
      <directionalLight position={[4, 6, 5]} intensity={1.5} castShadow shadow-mapSize-width={1024} shadow-mapSize-height={1024} />

      {/* Ground Kozo Deck */}
      <mesh position={[0, -1.25, 0]} receiveShadow>
        <boxGeometry args={[9, 0.18, 6]} />
        <meshStandardMaterial map={paperTex} color={pal.paper_secondary} roughness={0.96} />
      </mesh>

      {pillars.map((p, idx) => {
        const spr = spring({ frame: Math.max(0, frame - idx * 5), fps, config: { damping: 13, stiffness: 140 } });
        const targetH = Math.max(0.45, Math.min(2.6, p.heightRatio * 2.5));
        const curH = targetH * spr;
        const x = (idx - (pillars.length - 1) / 2) * 1.18;
        const mat = p.hot ? hotMat : idx % 2 === 0 ? blueMat : normalMat;
        const bounce = p.hot ? 1 + prosody.emphasisPulse * 0.08 : 1;

        return (
          <group key={idx} position={[x, -1.16 + (curH * bounce) / 2, (idx % 2 === 0 ? 0.18 : -0.18)]}>
            <mesh castShadow receiveShadow material={mat}>
              <boxGeometry args={[0.84, curH * bounce, 0.84]} />
            </mesh>
            {/* Die-cut ink cap edge */}
            <mesh position={[0, (curH * bounce) / 2 + 0.025, 0]}>
              <boxGeometry args={[0.88, 0.045, 0.88]} />
              <meshBasicMaterial color={pal.ink_hex} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

/**
 * Scene 9: Shadowbox3DDioramaScene
 * True lazy-mounted Three.js / R3F 2.5D Papercraft Shadowbox Theater with custom GLSL
 * cardstock edge & halftone shadow shaders + crisp foreground paper labels.
 */
export const Shadowbox3DDioramaScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);

  const title = String(beat.payload?.title || beat.role).toUpperCase();
  const pillars: Array<{ label: string; value?: string; heightRatio: number; hot?: boolean }> =
    Array.isArray(beat.payload?.pillars) && beat.payload.pillars.length > 0
      ? beat.payload.pillars.slice(0, 5)
      : [
          { label: 'Q1', value: '18%', heightRatio: 0.35 },
          { label: 'Q2', value: '42%', heightRatio: 0.55 },
          { label: 'Q3', value: '68%', heightRatio: 0.78 },
          { label: 'BREAK', value: '96%', heightRatio: 1.0, hot: true },
        ];

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: safe.contentW,
        height: safe.contentH,
        border: `5px solid ${pal.ink_hex}`,
        boxShadow: `12px 14px 0 ${pal.cardboard_edge}`,
        borderRadius: 10,
        overflow: 'hidden',
        backgroundColor: pal.paper_bg,
      }}
    >
      <ThreeCanvas
        width={Math.round(safe.contentW)}
        height={Math.round(safe.contentH)}
        flat
        shadows="percentage"
        camera={{ position: [0, 1.35, 5.4], fov: 38 }}
      >
        <PapercraftDioramaBlocks pillars={pillars} brand={brand} prosody={prosody} durationFrames={dur} />
      </ThreeCanvas>

      {/* Top Overlay Header */}
      <div style={{ position: 'absolute', top: 18, left: 24, right: 24, display: 'flex', justifyContent: 'space-between', alignItems: 'center', pointerEvents: 'none' }}>
        <div style={{ backgroundColor: pal.paper_rim, border: `3px solid ${pal.ink_hex}`, padding: '6px 16px', fontFamily: brand.font_display, fontSize: safe.isVertical ? 26 : 30, fontWeight: 900 }}>
          {title}
        </div>
        <div style={{ backgroundColor: pal.ink_hex, color: pal.paper_rim, padding: '5px 12px', fontFamily: brand.font_mono, fontSize: 13, fontWeight: 800 }}>
          3D SHADOWBOX
        </div>
      </div>

      {/* Bottom Cut-Paper Legend Strip */}
      <div style={{ position: 'absolute', bottom: 16, left: 20, right: 20, display: 'flex', justifyContent: 'space-around', gap: 10, pointerEvents: 'none' }}>
        {pillars.map((p, idx) => (
          <div
            key={idx}
            style={{
              backgroundColor: p.hot ? pal.accent_primary : pal.paper_rim,
              color: p.hot ? pal.paper_rim : pal.ink_hex,
              border: `3px solid ${pal.ink_hex}`,
              padding: '6px 14px',
              borderRadius: 6,
              textAlign: 'center',
              fontFamily: brand.font_mono,
              fontSize: 15,
              fontWeight: 900,
            }}
          >
            {p.label} {p.value ? `· ${p.value}` : ''}
          </div>
        ))}
      </div>
    </div>
  );
};
