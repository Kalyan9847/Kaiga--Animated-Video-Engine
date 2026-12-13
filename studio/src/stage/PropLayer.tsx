import React, { useMemo } from 'react';
import { staticFile, useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { PropShaderMode } from '../types';
import { KAMISHIBAI_STYLE, quantizeFrameOnTwos } from '../styles/StyleBible';
import {
  applyPaperCutFinish,
  makeCrispCutoutTexture,
  rasterizeSvgString,
} from '../utils/paperFinish';
import { useSuspenseResource } from '../utils/suspenseCache';

interface PropLayerProps {
  propPath: string;
  propKind: 'svg' | 'glb' | 'none';
  shaderMode: PropShaderMode;
  accentHex?: string;
  position?: [number, number, number];
  scale?: number;
  rotationY?: number;
  animateFloat?: boolean;
}

let cachedToonRamp: THREE.DataTexture | null = null;
function getTwoToneGradientMap(): THREE.DataTexture {
  if (cachedToonRamp) return cachedToonRamp;
  const data = new Uint8Array([
    158, 158, 168, 255,
    255, 255, 255, 255,
  ]);
  const tex = new THREE.DataTexture(data, 2, 1, THREE.RGBAFormat);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  cachedToonRamp = tex;
  return tex;
}

function makeInkOutlineMaterial(thickness: number): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    side: THREE.BackSide,
    uniforms: {
      uInkColor: { value: new THREE.Color(KAMISHIBAI_STYLE.inkColor) },
      uThickness: { value: thickness },
    },
    vertexShader: `
      uniform float uThickness;
      void main() {
        vec3 displaced = position + normalize(normal) * uThickness;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(displaced, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uInkColor;
      void main() {
        gl_FragColor = vec4(uInkColor, 1.0);
      }
    `,
  });
}

function applyCelInkOverride(root: THREE.Object3D): void {
  const gradMap = getTwoToneGradientMap();
  const meshes: THREE.Mesh[] = [];
  root.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) meshes.push(obj as THREE.Mesh);
  });

  for (const mesh of meshes) {
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    const origMat = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
    const origColor = (origMat as any)?.color ? (origMat as any).color.clone() : new THREE.Color('#E8E4DA');
    const origMap = (origMat as any)?.map || null;

    mesh.material = new THREE.MeshToonMaterial({
      color: origColor,
      map: origMap,
      gradientMap: gradMap,
    });

    // Skip rigid BackSide hulls on SkinnedMeshes (rigid hull does not follow bones)
    if ((mesh as THREE.SkinnedMesh).isSkinnedMesh) {
      continue;
    }

    if (!mesh.geometry.boundingBox) {
      mesh.geometry.computeBoundingBox();
    }
    const localSize = new THREE.Vector3();
    mesh.geometry.boundingBox?.getSize(localSize);
    const localMaxDim = Math.max(0.0005, localSize.x, localSize.y, localSize.z);
    const hull = new THREE.Mesh(
      mesh.geometry,
      makeInkOutlineMaterial(Math.max(0.00004, localMaxDim * 0.011))
    );
    hull.name = `${mesh.name}_ink_hull`;
    mesh.add(hull);
  }
}

function normalizeAndCenterScene(root: THREE.Object3D, targetSize = 1.05): void {
  root.updateMatrixWorld(true);
  root.traverse((obj) => {
    const skinned = obj as THREE.SkinnedMesh;
    if (skinned.isSkinnedMesh && skinned.skeleton) {
      skinned.skeleton.pose();
      skinned.updateMatrixWorld(true);
      skinned.skeleton.update();
    }
  });
  const box = new THREE.Box3().setFromObject(root);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);
  const maxDim = Math.max(0.001, size.x, size.y, size.z);
  const s = targetSize / maxDim;
  root.scale.multiplyScalar(s);
  root.position.set(-center.x * s, -center.y * s, -center.z * s);
  root.updateMatrixWorld(true);
}

const SvgCutoutProp: React.FC<{
  propPath: string;
  position: [number, number, number];
  scale: number;
  qFrame: number;
}> = ({ propPath, position, scale, qFrame }) => {
  const cleanRel = propPath.replace(/^assets\//, '');
  const texBundle = useSuspenseResource(`svg:${cleanRel}`, async () => {
    const resp = await fetch(staticFile(cleanRel));
    const svgText = await resp.text();
    const raw = await rasterizeSvgString(svgText, 512, 512);
    const padded = document.createElement('canvas');
    padded.width = 512;
    padded.height = 512;
    const pCtx = padded.getContext('2d')!;
    pCtx.drawImage(raw, 48, 48, 416, 416);
    const finished = applyPaperCutFinish(padded, 14, [4, 5]);
    return makeCrispCutoutTexture(finished);
  });

  return (
    <mesh
      position={position}
      scale={[scale, scale, 1]}
      rotation={[0, 0, Math.sin(qFrame * 0.15) * 0.04]}
      castShadow
      customDepthMaterial={texBundle.depthMaterial}
    >
      <planeGeometry args={[1.18, 1.18]} />
      <meshStandardMaterial
        map={texBundle.texture}
        transparent
        alphaTest={0.45}
        roughness={0.9}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
};

let sharedDracoLoader: DRACOLoader | null = null;
function getDracoLoader(): DRACOLoader {
  if (!sharedDracoLoader) {
    sharedDracoLoader = new DRACOLoader();
    sharedDracoLoader.setDecoderPath(staticFile('draco/').replace(/\/?$/, '/'));
    sharedDracoLoader.setDecoderConfig({ type: 'wasm' });
  }
  return sharedDracoLoader;
}

const GlbModelProp: React.FC<{
  propPath: string;
  shaderMode: PropShaderMode;
  position: [number, number, number];
  scale: number;
  spinY: number;
}> = ({ propPath, shaderMode, position, scale, spinY }) => {
  const cleanRel = propPath.replace(/^assets\//, '');
  const baseScene = useSuspenseResource(`glb:${cleanRel}`, async () => {
    const loader = new GLTFLoader();
    loader.setDRACOLoader(getDracoLoader());
    const gltf = await loader.loadAsync(staticFile(cleanRel));
    return gltf.scene;
  });

  const styledWrapper = useMemo(() => {
    const wrapper = new THREE.Group();
    const clone = SkeletonUtils.clone(baseScene);
    normalizeAndCenterScene(clone, 1.05);
    if (shaderMode === 'cel_ink') {
      applyCelInkOverride(clone);
    } else {
      clone.traverse((obj) => {
        const m = obj as THREE.Mesh;
        if (m.isMesh) {
          m.castShadow = true;
          m.receiveShadow = true;
        }
      });
    }
    wrapper.add(clone);
    return wrapper;
  }, [baseScene, shaderMode]);

  return (
    <group position={position} scale={[scale, scale, scale]} rotation={[0.14, spinY, 0]}>
      <primitive object={styledWrapper} />
    </group>
  );
};

export const PropLayer: React.FC<PropLayerProps> = ({
  propPath,
  propKind,
  shaderMode,
  position = [0.75, -0.45, KAMISHIBAI_STYLE.depthPlanes.foregroundPropZ],
  scale = 1.0,
  rotationY = 0.25,
  animateFloat = true,
}) => {
  const frame = useCurrentFrame();
  const qFrame = quantizeFrameOnTwos(frame, 24);

  if (propKind === 'none' || !propPath) return null;

  const pop = qFrame < 8 ? 1 + Math.exp(-0.45 * qFrame) * Math.sin(qFrame * 0.9) * 0.14 : 1;
  const floatY = animateFloat ? Math.sin(frame * 0.12) * 0.045 : 0;
  const spinY = rotationY + frame * 0.024;
  const pos: [number, number, number] = [position[0], position[1] + floatY, position[2]];

  if (propKind === 'svg') {
    return <SvgCutoutProp propPath={propPath} position={pos} scale={scale * pop} qFrame={qFrame} />;
  }

  return (
    <GlbModelProp
      propPath={propPath}
      shaderMode={shaderMode}
      position={pos}
      scale={scale * pop}
      spinY={spinY}
    />
  );
};
