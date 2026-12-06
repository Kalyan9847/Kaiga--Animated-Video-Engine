import React from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { Easing, interpolate, useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import { CameraSpec } from '../types';

const smoothEase = Easing.bezier(0.22, 1, 0.36, 1);
const whipEase = Easing.bezier(0.76, 0, 0.24, 1);

interface CameraRigV2Props {
  cameraSpec: CameraSpec;
  durationFrames: number;
  baseTarget?: [number, number, number];
  baseDistance?: number;
  impactOffsetFrames?: number;
}

/**
 * 14 sealed vertical-first camera moves (cinematic-skills/shot-director).
 * Handheld shake defaults to 0.0 (video-shotcraft Q3) and moves settle cleanly during hold_end_frames (R1).
 */
export const CameraRigV2: React.FC<CameraRigV2Props> = ({
  cameraSpec,
  durationFrames,
  baseTarget = [0, 0.14, 0],
  baseDistance = 5.35,
  impactOffsetFrames = -1,
}) => {
  const frame = useCurrentFrame();
  const { camera } = useThree();

  const hold = Math.min(Math.max(0, cameraSpec.hold_end_frames || 0), Math.max(0, durationFrames - 4));
  const moveDur = Math.max(2, durationFrames - hold - 1);
  const isWhip = cameraSpec.move.startsWith('whip_');

  const progress = interpolate(frame, [0, moveDur], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: isWhip ? whipEase : smoothEase,
  });

  const d0 = baseDistance / Math.max(0.65, cameraSpec.start_zoom || 1.0);
  const d1 = baseDistance / Math.max(0.65, cameraSpec.end_zoom || 1.06);

  const pos = new THREE.Vector3(baseTarget[0], baseTarget[1], baseDistance);
  const look = new THREE.Vector3(baseTarget[0], baseTarget[1], baseTarget[2]);
  let fov = 38;
  let rollZ = 0;

  switch (cameraSpec.move) {
    case 'push_in_slow': {
      pos.set(baseTarget[0], baseTarget[1] + 0.03 * progress, THREE.MathUtils.lerp(d0, Math.min(d1, d0 - 0.55), progress));
      fov = THREE.MathUtils.lerp(39, 36, progress);
      break;
    }
    case 'pull_out_reveal': {
      pos.set(baseTarget[0], baseTarget[1], THREE.MathUtils.lerp(Math.max(3.8, d0 - 0.55), d0 + 0.72, progress));
      fov = THREE.MathUtils.lerp(36, 40, progress);
      break;
    }
    case 'pedestal_up': {
      pos.set(baseTarget[0], THREE.MathUtils.lerp(baseTarget[1] - 0.32, baseTarget[1] + 0.24, progress), baseDistance);
      look.set(baseTarget[0], baseTarget[1] + 0.08 * progress, baseTarget[2]);
      break;
    }
    case 'pedestal_down': {
      pos.set(baseTarget[0], THREE.MathUtils.lerp(baseTarget[1] + 0.42, baseTarget[1] - 0.10, progress), baseDistance);
      break;
    }
    case 'tilt_up': {
      pos.set(baseTarget[0], baseTarget[1] - 0.15, baseDistance);
      look.set(baseTarget[0], THREE.MathUtils.lerp(baseTarget[1] - 0.35, baseTarget[1] + 0.25, progress), baseTarget[2]);
      break;
    }
    case 'tilt_down': {
      pos.set(baseTarget[0], baseTarget[1] + 0.22, baseDistance);
      look.set(baseTarget[0], THREE.MathUtils.lerp(baseTarget[1] + 0.38, baseTarget[1] - 0.12, progress), baseTarget[2]);
      break;
    }
    case 'truck_left': {
      const x = THREE.MathUtils.lerp(0.28, -0.18, progress);
      pos.set(baseTarget[0] + x, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + x * 0.45, baseTarget[1], baseTarget[2]);
      break;
    }
    case 'truck_right': {
      const x = THREE.MathUtils.lerp(-0.28, 0.18, progress);
      pos.set(baseTarget[0] + x, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + x * 0.45, baseTarget[1], baseTarget[2]);
      break;
    }
    case 'orbit_subtle': {
      const ang = THREE.MathUtils.lerp(-0.16, 0.16, progress);
      const r = baseDistance - 0.1;
      pos.set(baseTarget[0] + Math.sin(ang) * r, baseTarget[1] - 0.12 + 0.16 * progress, baseTarget[2] + Math.cos(ang) * r);
      break;
    }
    case 'whip_left': {
      const off = THREE.MathUtils.lerp(0.55, 0.0, progress);
      pos.set(baseTarget[0] + off, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + off * 0.3, baseTarget[1], baseTarget[2]);
      fov = 39 - 2.5 * Math.sin(progress * Math.PI);
      break;
    }
    case 'whip_right': {
      const off = THREE.MathUtils.lerp(-0.55, 0.0, progress);
      pos.set(baseTarget[0] + off, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + off * 0.3, baseTarget[1], baseTarget[2]);
      fov = 39 - 2.5 * Math.sin(progress * Math.PI);
      break;
    }
    case 'dutch_accent': {
      pos.set(baseTarget[0], baseTarget[1], THREE.MathUtils.lerp(d0 + 0.15, d0 - 0.2, progress));
      rollZ = THREE.MathUtils.lerp(-0.045, 0.025, progress);
      break;
    }
    case 'rack_focus_prop': {
      pos.set(THREE.MathUtils.lerp(baseTarget[0], baseTarget[0] + 0.16, progress), baseTarget[1], THREE.MathUtils.lerp(d0, d0 - 0.45, progress));
      fov = THREE.MathUtils.lerp(39, 34, progress);
      break;
    }
    case 'static_clean':
    default: {
      pos.set(baseTarget[0], baseTarget[1], d0);
      fov = 37.5;
      break;
    }
  }

  // Subtle single impact settle (never continuous jitter!)
  if (impactOffsetFrames >= 2 && frame >= impactOffsetFrames && frame < impactOffsetFrames + 6) {
    const dt = frame - impactOffsetFrames;
    const jolt = Math.exp(-0.5 * dt) * Math.sin(dt * 1.9);
    pos.z -= Math.max(0, 1 - dt / 6) * 0.14;
    pos.y += jolt * 0.04;
  }

  if ((cameraSpec.handheld_shake || 0) > 0) {
    const amp = cameraSpec.handheld_shake;
    pos.x += amp * Math.sin(frame * 0.31);
    pos.y += amp * Math.sin(frame * 0.47 + 0.9);
  }

  const applyCamera = () => {
    camera.position.copy(pos);
    camera.lookAt(look);
    camera.rotateZ(rollZ);
    if (camera instanceof THREE.PerspectiveCamera && camera.fov !== fov) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }
  };

  applyCamera();
  useFrame(() => {
    applyCamera();
  });

  return null;
};
