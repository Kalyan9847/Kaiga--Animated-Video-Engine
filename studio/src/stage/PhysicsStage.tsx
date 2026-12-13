import React from 'react';
import { staticFile, useCurrentFrame } from 'remotion';
import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { PhysicsPresetType } from '../types';
import { KAMISHIBAI_STYLE, seededNoise } from '../styles/StyleBible';
import { applyPaperCutFinish, makeCrispCutoutTexture, rasterizeSvgString } from '../utils/paperFinish';
import { useSuspenseResource } from '../utils/suspenseCache';

interface PhysicsStageProps {
  preset: PhysicsPresetType;
  durationFrames: number;
  accentHex?: string;
  impactFrameOffset?: number;
  propPath?: string;
  origin?: [number, number, number];
}

interface PrebakedSimulation {
  bodyCount: number;
  frames: number;
  halfExtents: [number, number, number][];
  colors: string[];
  shapes: ('box' | 'sphere')[];
  transforms: Float32Array;
}

let rapierInitPromise: Promise<void> | null = null;
function ensureRapierInit(): Promise<void> {
  if (!rapierInitPromise) {
    rapierInitPromise = RAPIER.init();
  }
  return rapierInitPromise;
}

async function bakeRapierSimulation(
  preset: PhysicsPresetType,
  totalFrames: number,
  accentHex: string,
  impactFrameOffset: number
): Promise<PrebakedSimulation> {
  await ensureRapierInit();

  const world = new RAPIER.World({ x: 0.0, y: -11.5, z: 0.0 });
  world.integrationParameters.dt = 1.0 / 24.0;

  const floorDesc = RAPIER.ColliderDesc.cuboid(4.5, 0.15, 3.0)
    .setTranslation(0, -1.5, 0)
    .setRestitution(0.32)
    .setFriction(0.65);
  world.createCollider(floorDesc);

  const bodies: RAPIER.RigidBody[] = [];
  const halfExtents: [number, number, number][] = [];
  const colors: string[] = [];
  const shapes: ('box' | 'sphere')[] = [];
  const palette = [accentHex, KAMISHIBAI_STYLE.paperRim, '#3B82F6', '#FACC15', '#2A2533'];

  if (preset === 'clone_stack') {
    const count = 16;
    for (let i = 0; i < count; i++) {
      const col = (i % 3) - 1;
      const row = Math.floor(i / 3);
      const sx = 0.16 + seededNoise(i + 1) * 0.05;
      const sy = 0.18 + seededNoise(i + 17) * 0.05;
      const sz = 0.15;
      const startX = col * 0.36 + (seededNoise(i * 3) - 0.5) * 0.1;
      const startY = 1.4 + row * 0.48;
      const startZ = (seededNoise(i * 7) - 0.5) * 0.24;

      const rb = world.createRigidBody(
        RAPIER.RigidBodyDesc.dynamic()
          .setTranslation(startX, startY, startZ)
          .setRotation({ x: 0, y: 0, z: (seededNoise(i * 11) - 0.5) * 0.3, w: 1 })
      );
      world.createCollider(
        RAPIER.ColliderDesc.cuboid(sx, sy, sz).setRestitution(0.28).setFriction(0.6),
        rb
      );
      bodies.push(rb);
      halfExtents.push([sx, sy, sz]);
      colors.push(i % 4 === 0 ? accentHex : i % 2 === 0 ? KAMISHIBAI_STYLE.paperRim : '#D8D3C6');
      shapes.push('box');
    }
  } else if (preset === 'gravity_pour') {
    const count = 36;
    for (let i = 0; i < count; i++) {
      const r = 0.15 + seededNoise(i + 5) * 0.07;
      const startX = (seededNoise(i * 13) - 0.5) * 1.4;
      const startY = 1.2 + Math.floor(i / 4) * 0.45 + seededNoise(i * 19) * 0.25;
      const startZ = (seededNoise(i * 23) - 0.5) * 0.9;

      const rb = world.createRigidBody(
        RAPIER.RigidBodyDesc.dynamic().setTranslation(startX, startY, startZ)
      );
      world.createCollider(
        RAPIER.ColliderDesc.ball(r).setRestitution(0.55).setFriction(0.4),
        rb
      );
      bodies.push(rb);
      halfExtents.push([r, r, r]);
      colors.push(palette[i % palette.length]);
      shapes.push('sphere');
    }
  } else {
    const cols = 4;
    const rows = 4;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const idx = r * cols + c;
        const x = (c - 1.5) * 0.56;
        const y = (r - 1.0) * 0.58;
        const rb = world.createRigidBody(
          RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(x, y, 0.25)
        );
        world.createCollider(
          RAPIER.ColliderDesc.cuboid(0.25, 0.26, 0.04).setRestitution(0.45),
          rb
        );
        bodies.push(rb);
        halfExtents.push([0.25, 0.26, 0.04]);
        colors.push(idx % 5 === 0 ? accentHex : KAMISHIBAI_STYLE.paperRim);
        shapes.push('box');
      }
    }
  }

  const bodyCount = bodies.length;
  const frames = Math.max(1, totalFrames);
  const transforms = new Float32Array(frames * bodyCount * 7);
  const burstFrame = Math.max(2, impactFrameOffset > 0 ? impactFrameOffset : 8);

  for (let f = 0; f < frames; f++) {
    if (preset === 'panel_shatter' && f === burstFrame) {
      for (let i = 0; i < bodyCount; i++) {
        const b = bodies[i];
        b.setBodyType(RAPIER.RigidBodyType.Dynamic, true);
        const pos = b.translation();
        b.applyImpulse(
          {
            x: pos.x * 3.8 + (seededNoise(i * 7) - 0.5) * 2.2,
            y: pos.y * 2.5 + 3.2,
            z: 2.5 + seededNoise(i * 19) * 3.0,
          },
          true
        );
        b.applyTorqueImpulse(
          {
            x: (seededNoise(i * 3) - 0.5) * 0.6,
            y: (seededNoise(i * 5) - 0.5) * 0.6,
            z: (seededNoise(i * 11) - 0.5) * 0.6,
          },
          true
        );
      }
    }

    world.step();

    const base = f * bodyCount * 7;
    for (let i = 0; i < bodyCount; i++) {
      const t = bodies[i].translation();
      const q = bodies[i].rotation();
      const ptr = base + i * 7;
      transforms[ptr] = t.x;
      transforms[ptr + 1] = t.y;
      transforms[ptr + 2] = t.z;
      transforms[ptr + 3] = q.x;
      transforms[ptr + 4] = q.y;
      transforms[ptr + 5] = q.z;
      transforms[ptr + 6] = q.w;
    }
  }

  return { bodyCount, frames, halfExtents, colors, shapes, transforms };
}

export const PhysicsStage: React.FC<PhysicsStageProps> = ({
  preset,
  durationFrames,
  accentHex = KAMISHIBAI_STYLE.defaultAccent,
  impactFrameOffset = 10,
  propPath,
  origin = [0, 0, 0.8],
}) => {
  const frame = useCurrentFrame();
  if (preset === 'none') return null;

  const sim = useSuspenseResource(
    `rapier:${preset}:${durationFrames}:${accentHex}:${impactFrameOffset}`,
    () => bakeRapierSimulation(preset, durationFrames, accentHex, impactFrameOffset)
  );

  const cleanRel = propPath ? propPath.replace(/^assets\//, '') : '';
  const propTex = useSuspenseResource(`phys-svg:${cleanRel || 'none'}`, async () => {
    if (!cleanRel) return null;
    const resp = await fetch(staticFile(cleanRel));
    const svgText = await resp.text();
    const raw = await rasterizeSvgString(svgText, 256, 256);
    return makeCrispCutoutTexture(applyPaperCutFinish(raw, 8, [2, 3]));
  });

  const clampedFrame = Math.min(sim.frames - 1, Math.max(0, frame));
  const base = clampedFrame * sim.bodyCount * 7;

  return (
    <group position={origin}>
      {Array.from({ length: sim.bodyCount }).map((_, idx) => {
        const ptr = base + idx * 7;
        const px = sim.transforms[ptr];
        const py = sim.transforms[ptr + 1];
        const pz = sim.transforms[ptr + 2];
        const qx = sim.transforms[ptr + 3];
        const qy = sim.transforms[ptr + 4];
        const qz = sim.transforms[ptr + 5];
        const qw = sim.transforms[ptr + 6];
        const [hx, hy, hz] = sim.halfExtents[idx];
        const color = sim.colors[idx];

        if (propTex) {
          const s = Math.max(0.28, hx * 2.4);
          return (
            <mesh key={idx} position={[px, py, pz]} quaternion={[qx, qy, qz, qw]} castShadow>
              <planeGeometry args={[s, s]} />
              <meshStandardMaterial map={propTex.texture} transparent alphaTest={0.4} side={THREE.DoubleSide} />
            </mesh>
          );
        }

        return (
          <group key={idx} position={[px, py, pz]} quaternion={[qx, qy, qz, qw]}>
            <mesh castShadow receiveShadow>
              {sim.shapes[idx] === 'sphere' ? (
                <sphereGeometry args={[hx, 18, 14]} />
              ) : (
                <boxGeometry args={[hx * 2, hy * 2, hz * 2]} />
              )}
              <meshToonMaterial color={color} />
            </mesh>
            <mesh scale={[1.07, 1.07, 1.07]}>
              {sim.shapes[idx] === 'sphere' ? (
                <sphereGeometry args={[hx, 18, 14]} />
              ) : (
                <boxGeometry args={[hx * 2, hy * 2, hz * 2]} />
              )}
              <meshBasicMaterial color={KAMISHIBAI_STYLE.inkColor} side={THREE.BackSide} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};
