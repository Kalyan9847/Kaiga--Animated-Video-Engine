import React from 'react';
import { useThree, useFrame } from '@react-three/fiber';
import { useCurrentFrame, interpolate, Easing } from 'remotion';
import * as THREE from 'three';
import { CameraMoveType } from '../types';

const smoothEase = Easing.bezier(0.22, 1, 0.36, 1);
const whipEase = Easing.bezier(0.76, 0, 0.24, 1);

interface CameraRigProps {
  move: CameraMoveType;
  durationFrames: number;
  baseTarget?: [number, number, number];
  baseDistance?: number;
  impactFrameOffset?: number;
  shakeAmp?: number;
}

function deterministicHandheld(frame: number, amp: number): [number, number] {
  return [
    amp * (Math.sin(frame * 0.31) + 0.55 * Math.sin(frame * 0.83 + 1.7)),
    amp * (Math.sin(frame * 0.47 + 0.9) + 0.45 * Math.sin(frame * 1.13 + 3.1)),
  ];
}

/**
 * 8 deterministic shot-director camera rigs operating at smooth 24fps.
 * Every move has a sealed start, end, easing curve, and safe 9:16 vertical framing.
 */
export const CameraRig: React.FC<CameraRigProps> = ({
  move,
  durationFrames,
  baseTarget = [0, 0.15, 0],
  baseDistance = 5.4,
  impactFrameOffset = -1,
  shakeAmp = 0.014,
}) => {
  const frame = useCurrentFrame();
  const { camera } = useThree();

  const dur = Math.max(2, durationFrames - 1);
  const progress = interpolate(frame, [0, dur], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: move.startsWith('whip_') ? whipEase : smoothEase,
  });

  const pos = new THREE.Vector3(baseTarget[0], baseTarget[1], baseDistance);
  const look = new THREE.Vector3(baseTarget[0], baseTarget[1], baseTarget[2]);
  let fov = 38;
  let rollZ = 0;

  switch (move) {
    case 'dolly_push_in': {
      pos.set(
        baseTarget[0] + 0.05 * (1 - progress),
        baseTarget[1] + 0.04 * progress,
        THREE.MathUtils.lerp(baseDistance + 0.55, baseDistance - 0.65, progress)
      );
      fov = THREE.MathUtils.lerp(40, 36, progress);
      break;
    }
    case 'dolly_pull_out': {
      pos.set(
        baseTarget[0] - 0.06 * progress,
        baseTarget[1] - 0.04 * (1 - progress),
        THREE.MathUtils.lerp(baseDistance - 0.65, baseDistance + 0.85, progress)
      );
      fov = THREE.MathUtils.lerp(36, 41, progress);
      break;
    }
    case 'low_angle_orbit': {
      const angle = THREE.MathUtils.lerp(-0.22, 0.22, progress);
      const r = baseDistance - 0.15;
      pos.set(
        baseTarget[0] + Math.sin(angle) * r,
        baseTarget[1] - 0.45 + 0.25 * progress,
        baseTarget[2] + Math.cos(angle) * r
      );
      look.set(baseTarget[0], baseTarget[1] + 0.16, baseTarget[2]);
      fov = 40;
      break;
    }
    case 'whip_pan_left': {
      const panOffset = THREE.MathUtils.lerp(0.62, -0.05, progress);
      pos.set(baseTarget[0] + panOffset, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + panOffset * 0.35, baseTarget[1], baseTarget[2]);
      fov = 40 - 3 * Math.sin(progress * Math.PI);
      break;
    }
    case 'whip_pan_right': {
      const panOffset = THREE.MathUtils.lerp(-0.62, 0.05, progress);
      pos.set(baseTarget[0] + panOffset, baseTarget[1], baseDistance);
      look.set(baseTarget[0] + panOffset * 0.35, baseTarget[1], baseTarget[2]);
      fov = 40 - 3 * Math.sin(progress * Math.PI);
      break;
    }
    case 'dutch_tilt': {
      pos.set(
        baseTarget[0] + 0.1 * progress,
        baseTarget[1] + 0.05,
        THREE.MathUtils.lerp(baseDistance + 0.25, baseDistance - 0.25, progress)
      );
      rollZ = THREE.MathUtils.lerp(-0.07, 0.05, progress);
      fov = 39;
      break;
    }
    case 'top_down_drop': {
      pos.set(
        baseTarget[0],
        THREE.MathUtils.lerp(baseTarget[1] + 1.45, baseTarget[1] + 0.12, progress),
        THREE.MathUtils.lerp(baseDistance, baseDistance + 0.25, progress)
      );
      look.set(baseTarget[0], baseTarget[1] - 0.1 * (1 - progress), baseTarget[2]);
      fov = 41;
      break;
    }
    case 'static_tension':
    default: {
      pos.set(
        baseTarget[0],
        baseTarget[1],
        THREE.MathUtils.lerp(baseDistance, baseDistance - 0.3, progress)
      );
      fov = 37;
      break;
    }
  }

  // Impact hit micro-jolt synced cleanly to the impact word frame
  if (impactFrameOffset >= 0 && frame >= impactFrameOffset && frame < impactFrameOffset + 7) {
    const dt = frame - impactFrameOffset;
    const decay = Math.exp(-0.42 * dt) * Math.sin(dt * 2.1);
    pos.x += decay * 0.14;
    pos.y += decay * 0.11;
    pos.z -= Math.max(0, 1 - dt / 6) * 0.28;
  }

  const [hx, hy] = deterministicHandheld(frame, shakeAmp);
  pos.x += hx;
  pos.y += hy;
  look.x += hx * 0.55;
  look.y += hy * 0.55;

  const applyCamera = () => {
    camera.position.copy(pos);
    camera.lookAt(look);
    camera.rotateZ(rollZ);
    if (camera instanceof THREE.PerspectiveCamera) {
      if (camera.fov !== fov) {
        camera.fov = fov;
        camera.updateProjectionMatrix();
      }
    }
  };

  // Apply synchronously AND in useFrame so R3F/Remotion still/frame renders always match
  applyCamera();
  useFrame(() => {
    applyCamera();
  });

  return null;
};
