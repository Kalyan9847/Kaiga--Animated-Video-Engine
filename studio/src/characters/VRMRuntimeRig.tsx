import React from 'react';
import { staticFile, useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRM, VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import {
  CharacterPalette,
  EmotionType,
  PoseType,
  VisemeCode,
  VisemeSpan,
} from '../types';
import { quantizeFrameOnTwos } from '../styles/StyleBible';
import { useSuspenseResource } from '../utils/suspenseCache';

interface VRMRuntimeRigProps {
  vrmUrl?: string;
  palette: CharacterPalette;
  pose: PoseType;
  emotion: EmotionType;
  visemes?: VisemeSpan[];
  beatStartFrame?: number;
  position?: [number, number, number];
  scale?: number;
}

const POSE_ANGLES: Record<PoseType, Record<string, [number, number, number]>> = {
  idle: {
    leftUpperArm: [0.05, 0.12, -1.18],
    rightUpperArm: [0.05, -0.12, 1.18],
    leftLowerArm: [0, 0.22, -0.12],
    rightLowerArm: [0, -0.22, 0.12],
    head: [0, 0, 0],
    spine: [0, 0, 0],
  },
  pointing: {
    leftUpperArm: [0.05, 0.12, -1.18],
    rightUpperArm: [-0.25, -1.25, 0.18],
    rightLowerArm: [0, -0.1, 0.05],
    head: [-0.04, -0.14, 0],
    spine: [0, -0.12, 0],
  },
  shocked: {
    leftUpperArm: [0.15, 0.65, -0.52],
    rightUpperArm: [0.15, -0.65, 0.52],
    leftLowerArm: [0, 1.35, 0.85],
    rightLowerArm: [0, -1.35, -0.85],
    head: [-0.10, 0, 0],
    spine: [-0.08, 0, 0],
  },
  arms_crossed: {
    leftUpperArm: [0.25, 0.75, -0.85],
    rightUpperArm: [0.25, -0.75, 0.85],
    leftLowerArm: [0, 1.45, -0.15],
    rightLowerArm: [0, -1.45, 0.15],
    head: [0.04, 0.1, 0],
    spine: [0, 0.08, 0],
  },
  sword_slash: {
    leftUpperArm: [0.1, 0.2, -1.05],
    rightUpperArm: [-0.35, -1.15, 0.72],
    rightLowerArm: [0, -0.35, 0.2],
    head: [0.05, -0.22, -0.05],
    spine: [0.15, -0.32, -0.06],
  },
  head_tilt: {
    leftUpperArm: [0.05, 0.12, -1.18],
    rightUpperArm: [0.05, -0.12, 1.18],
    head: [0.04, 0.08, 0.26],
    spine: [0, 0, 0.05],
  },
};

export const VRMRuntimeRig: React.FC<VRMRuntimeRigProps> = ({
  vrmUrl = 'vrm_optional/Seed-san.vrm',
  palette,
  pose,
  emotion,
  visemes = [],
  beatStartFrame = 0,
  position = [0, -1.35, 0],
  scale = 1.65,
}) => {
  const frame = useCurrentFrame();
  const qFrame = quantizeFrameOnTwos(frame, 24);
  const absFrame = beatStartFrame + qFrame;

  const vrm = useSuspenseResource(`vrm:${vrmUrl}:${palette.hair_hex}`, async () => {
    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    const gltf = await loader.loadAsync(staticFile(vrmUrl));
    const loaded = gltf.userData.vrm as VRM;
    VRMUtils.removeUnnecessaryVertices(gltf.scene);
    VRMUtils.combineSkeletons(gltf.scene);

    loaded.scene.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.castShadow = true;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const mat of mats as any[]) {
        if (!mat) continue;
        const isFaceOrEye = /face|eye|brow|lash|mouth/i.test(mat.name || mesh.name || '');
        if (mat.isMToonMaterial) {
          mat.shadingToonyFactor = 0.95;
          mat.shadingShiftFactor = -0.08;
          if (mat.shadeColorFactor) mat.shadeColorFactor.set('#B9B5C9');
          if (mat.outlineWidthMode !== undefined) {
            mat.outlineWidthFactor = isFaceOrEye ? 0.0 : 0.0016;
          }
          if (/hair/i.test(mat.name || mesh.name || '')) {
            mat.color?.lerp(new THREE.Color(palette.hair_hex), 0.35);
          }
          mat.needsUpdate = true;
        }
      }
    });
    return loaded;
  });

  const preset = POSE_ANGLES[pose] || POSE_ANGLES.idle;
  if (vrm.humanoid) {
    for (const boneName of ['hips', 'spine', 'chest', 'head', 'leftUpperArm', 'leftLowerArm', 'rightUpperArm', 'rightLowerArm'] as const) {
      const node = vrm.humanoid.getNormalizedBoneNode(boneName);
      if (!node) continue;
      const rot = preset[boneName] || [0, 0, 0];
      node.rotation.set(rot[0], rot[1], rot[2]);
    }
  }

  if (vrm.expressionManager) {
    for (const name of ['aa', 'ih', 'ou', 'ee', 'oh', 'happy', 'angry', 'sad', 'surprised', 'relaxed', 'blink']) {
      vrm.expressionManager.setValue(name, 0);
    }
    if (emotion === 'excited') vrm.expressionManager.setValue('happy', 0.85);
    else if (emotion === 'angry') vrm.expressionManager.setValue('angry', 0.9);
    else if (emotion === 'sad') vrm.expressionManager.setValue('sad', 0.85);
    else if (emotion === 'shocked') vrm.expressionManager.setValue('surprised', 1.0);
    else if (emotion === 'smug') vrm.expressionManager.setValue('relaxed', 0.7);

    const blinkMod = qFrame % 78;
    if (blinkMod === 36 || blinkMod === 38) vrm.expressionManager.setValue('blink', 1.0);

    let activeViseme: VisemeCode = 'closed';
    for (const v of visemes) {
      if (absFrame >= v.start_frame && absFrame <= v.end_frame) {
        activeViseme = v.viseme;
        break;
      }
    }
    if (activeViseme !== 'closed') {
      vrm.expressionManager.setValue(activeViseme, 0.85);
    }
    vrm.expressionManager.update();
  }

  vrm.update(1 / 24);
  return <primitive object={vrm.scene} position={position} scale={scale} />;
};
