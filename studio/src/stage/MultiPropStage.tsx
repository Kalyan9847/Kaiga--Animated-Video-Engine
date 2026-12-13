import React, { useMemo } from 'react';
import { Easing, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { CharacterAction, StagedProp, ThemeTokens } from '../types';
import { applyPaperCutFinish, makeCrispCutoutTexture, rasterizeSvgString } from '../utils/paperFinish';
import { useSuspenseResource } from '../utils/suspenseCache';

interface MultiPropStageProps {
  propsList: StagedProp[];
  stance: CharacterAction['stance'];
  theme: ThemeTokens;
}

/**
 * Stance-aware 3D safe-zone slots guaranteed clear of the character's head/eyes
 * and clear of the lower-third caption safe zone (Y >= -0.45) & top card (Y <= 1.15).
 */
function resolveSafeSlotPosition(
  slot: StagedProp['slot'],
  stance: CharacterAction['stance'],
  idx: number
): [number, number, number] {
  if (stance === 'left_third') {
    const map: Record<StagedProp['slot'], [number, number, number]> = {
      top_right: [0.48, 0.72, 0.45],
      mid_right: [0.50, 0.16, 0.52],
      top_left: [-0.62, 0.96, -0.15],
      mid_left: [-0.64, 0.25, -0.25],
      held_right_hand: [0.22, -0.20, 0.75],
      orbit_halo: [0.50, 0.48, 0.4],
      background_float: [0.58, 0.85, -0.8],
    };
    return map[slot] || [0.48, 0.68 - idx * 0.52, 0.48];
  }
  if (stance === 'right_third') {
    const map: Record<StagedProp['slot'], [number, number, number]> = {
      top_left: [-0.48, 0.72, 0.45],
      mid_left: [-0.50, 0.16, 0.52],
      top_right: [0.62, 0.96, -0.15],
      mid_right: [0.64, 0.25, -0.25],
      held_right_hand: [-0.22, -0.20, 0.75],
      orbit_halo: [-0.50, 0.48, 0.4],
      background_float: [-0.58, 0.85, -0.8],
    };
    return map[slot] || [-0.48, 0.68 - idx * 0.52, 0.48];
  }
  // Centered / close_bust: keep props flanking cleanly to left/right corners away from face!
  const flank: [number, number, number][] = [
    [0.54, 0.76, 0.42],
    [-0.54, 0.76, 0.42],
    [0.56, 0.14, 0.48],
    [-0.56, 0.14, 0.48],
  ];
  return flank[idx % flank.length];
}

const SvgBadgeProp: React.FC<{
  prop: StagedProp;
  pos: [number, number, number];
  theme: ThemeTokens;
}> = ({ prop, pos, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cleanRel = prop.resolved_path.replace(/^assets\//, '');

  const texBundle = useSuspenseResource(`svg2:${cleanRel}:${theme.theme_id}`, async () => {
    const resp = await fetch(staticFile(cleanRel));
    const svgText = await resp.text();
    const raw = await rasterizeSvgString(svgText, 480, 480);
    const padded = document.createElement('canvas');
    padded.width = 512;
    padded.height = 512;
    const pCtx = padded.getContext('2d')!;
    pCtx.drawImage(raw, 48, 48, 416, 416);
    const finished =
      theme.paper_grain > 0.12 ? applyPaperCutFinish(padded, 12, [3, 4]) : padded;
    return makeCrispCutoutTexture(finished);
  });

  const localF = Math.max(0, frame - (prop.enter_delay_frames || 0));
  const visible = frame >= (prop.enter_delay_frames || 0);
  if (!visible) return null;

  const spr = spring({ frame: localF, fps, config: { damping: 12, stiffness: 150, mass: 0.65 } });
  const baseScale = 0.56 * (prop.scale || 1.0);
  const animScale =
    prop.enter_anim === 'fade_scale'
      ? interpolate(localF, [0, 8], [0.75, 1.0], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) })
      : spr;
  const slideOffset =
    prop.enter_anim === 'slide_in'
      ? (1 - spr) * (pos[0] >= 0 ? 0.65 : -0.65)
      : prop.enter_anim === 'drop_bounce'
        ? (1 - spr) * 0.85
        : 0;
  const floatY = Math.sin((frame + prop.enter_delay_frames) * 0.11) * 0.04;
  const rotZ = Math.sin((frame + prop.enter_delay_frames) * 0.09) * 0.04;

  return (
    <mesh
      position={[
        pos[0] + (prop.enter_anim === 'slide_in' ? slideOffset : 0),
        pos[1] + floatY + (prop.enter_anim === 'drop_bounce' ? slideOffset : 0),
        pos[2],
      ]}
      scale={[baseScale * animScale, baseScale * animScale, 1]}
      rotation={[0, 0, rotZ]}
      castShadow
      customDepthMaterial={texBundle.depthMaterial}
    >
      <planeGeometry args={[1.05, 1.05]} />
      <meshStandardMaterial
        map={texBundle.texture}
        transparent
        alphaTest={0.42}
        roughness={0.88}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
};

let sharedDracoLoaderV2: DRACOLoader | null = null;
function getDracoLoader(): DRACOLoader {
  if (!sharedDracoLoaderV2) {
    sharedDracoLoaderV2 = new DRACOLoader();
    sharedDracoLoaderV2.setDecoderPath(staticFile('draco/').replace(/\/?$/, '/'));
    sharedDracoLoaderV2.setDecoderConfig({ type: 'wasm' });
  }
  return sharedDracoLoaderV2;
}

const GlbStageProp: React.FC<{
  prop: StagedProp;
  pos: [number, number, number];
}> = ({ prop, pos }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cleanRel = prop.resolved_path.replace(/^assets\//, '');
  const baseScene = useSuspenseResource(`glb2:${cleanRel}`, async () => {
    const loader = new GLTFLoader();
    loader.setDRACOLoader(getDracoLoader());
    const gltf = await loader.loadAsync(staticFile(cleanRel));
    return gltf.scene;
  });

  const cloned = useMemo(() => {
    const c = SkeletonUtils.clone(baseScene);
    const box = new THREE.Box3().setFromObject(c);
    const sz = new THREE.Vector3();
    const ctr = new THREE.Vector3();
    box.getSize(sz);
    box.getCenter(ctr);
    const s = 0.74 / Math.max(0.001, sz.x, sz.y, sz.z);
    c.scale.multiplyScalar(s);
    c.position.set(-ctr.x * s, -ctr.y * s, -ctr.z * s);
    return c;
  }, [baseScene]);

  const localF = Math.max(0, frame - (prop.enter_delay_frames || 0));
  if (frame < (prop.enter_delay_frames || 0)) return null;
  const spr = spring({ frame: localF, fps, config: { damping: 12, stiffness: 140 } });
  const sc = 0.50 * (prop.scale || 1.0) * spr;

  return (
    <group position={[pos[0], pos[1] + Math.sin(frame * 0.1) * 0.04, pos[2]]} scale={[sc, sc, sc]} rotation={[0.14, 0.25 + frame * 0.025, 0]}>
      <primitive object={cloned} />
    </group>
  );
};

export const MultiPropStage: React.FC<MultiPropStageProps> = ({ propsList, stance, theme }) => {
  return (
    <group>
      {(propsList || []).slice(0, 4).map((prop, idx) => {
        if (!prop.resolved_path || prop.kind === 'none') return null;
        const pos = resolveSafeSlotPosition(prop.slot, stance, idx);
        if (prop.kind === 'glb') {
          return <GlbStageProp key={prop.prop_id || idx} prop={prop} pos={pos} />;
        }
        return <SvgBadgeProp key={prop.prop_id || idx} prop={prop} pos={pos} theme={theme} />;
      })}
    </group>
  );
};
