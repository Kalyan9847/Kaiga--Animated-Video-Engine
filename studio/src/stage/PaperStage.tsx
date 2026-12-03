import React, { useMemo } from 'react';
import { useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import { KAMISHIBAI_STYLE } from '../styles/StyleBible';
import { getPaperGrainCanvas } from '../utils/paperFinish';

interface PaperStageProps {
  accentHex?: string;
  variant?: 'default' | 'dramatic' | 'diagram';
}

export const PaperStage: React.FC<PaperStageProps> = ({
  accentHex = KAMISHIBAI_STYLE.defaultAccent,
  variant = 'default',
}) => {
  const frame = useCurrentFrame();

  const paperTexture = useMemo(() => {
    const grain = getPaperGrainCanvas(256);
    const tex = new THREE.CanvasTexture(grain);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 5);
    tex.needsUpdate = true;
    return tex;
  }, []);

  const drift = Math.sin(frame * 0.04) * 0.07;
  const wallColor = variant === 'dramatic' ? '#F3EEE2' : KAMISHIBAI_STYLE.paperBg;

  return (
    <group>
      <color attach="background" args={[wallColor]} />
      <ambientLight intensity={KAMISHIBAI_STYLE.lighting.ambientIntensity} />
      <directionalLight
        position={KAMISHIBAI_STYLE.lighting.keyPosition}
        color={KAMISHIBAI_STYLE.lighting.keyColor}
        intensity={KAMISHIBAI_STYLE.lighting.keyIntensity}
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-camera-near={0.5}
        shadow-camera-far={20}
        shadow-camera-left={-4.5}
        shadow-camera-right={4.5}
        shadow-camera-top={5.5}
        shadow-camera-bottom={-4.5}
        shadow-bias={-0.0004}
      />
      <directionalLight
        position={[-3.2, 1.5, 3.0]}
        color={KAMISHIBAI_STYLE.lighting.fillColor}
        intensity={KAMISHIBAI_STYLE.lighting.fillIntensity}
      />

      {/* Plane 1: Warm Archival Kozo Paper Backplate */}
      <mesh position={[0, 0.2, KAMISHIBAI_STYLE.depthPlanes.backdropZ]} receiveShadow>
        <planeGeometry args={[20, 28]} />
        <meshStandardMaterial map={paperTexture} color={wallColor} roughness={0.98} />
      </mesh>

      {/* Architectural grid lines strictly on ExplainerDiagramCard */}
      {variant === 'diagram' && (
        <gridHelper
          args={[14, 24, accentHex, '#DDD6C7']}
          position={[0, 0.2, KAMISHIBAI_STYLE.depthPlanes.backdropZ + 0.05]}
          rotation={[Math.PI / 2, 0, 0]}
        />
      )}

      {/* Plane 2: Subtle Layered Cut-Paper Diorama Panels (no heavy black blocks!) */}
      <group position={[drift, 0, KAMISHIBAI_STYLE.depthPlanes.midgroundZ]}>
        <mesh position={[-2.15, -0.1, 0]} rotation={[0, 0.06, -0.04]} castShadow receiveShadow>
          <boxGeometry args={[1.6, 4.6, 0.04]} />
          <meshStandardMaterial map={paperTexture} color="#EDE6D6" roughness={0.95} />
        </mesh>
        <mesh position={[-1.34, -0.1, 0.025]} rotation={[0, 0.06, -0.04]}>
          <boxGeometry args={[0.028, 4.6, 0.02]} />
          <meshBasicMaterial color={KAMISHIBAI_STYLE.inkColor} />
        </mesh>

        <mesh position={[2.2, 0.05, -0.35]} rotation={[0, -0.06, 0.04]} castShadow receiveShadow>
          <boxGeometry args={[1.7, 4.4, 0.04]} />
          <meshStandardMaterial map={paperTexture} color="#EDE6D6" roughness={0.95} />
        </mesh>
        <mesh position={[1.38, 0.65, -0.31]} rotation={[0, -0.06, 0.04]}>
          <boxGeometry args={[0.08, 2.8, 0.03]} />
          <meshStandardMaterial color={accentHex} roughness={0.75} />
        </mesh>
      </group>

      {/* Grounded Cut-Paper Stage Deck */}
      <mesh position={[0, -1.78, -0.8]} receiveShadow>
        <boxGeometry args={[12, 0.22, 10]} />
        <meshStandardMaterial map={paperTexture} color={KAMISHIBAI_STYLE.paperSecondary} roughness={0.96} />
      </mesh>
      <mesh position={[0, -1.67, 4.18]}>
        <boxGeometry args={[12, 0.035, 0.04]} />
        <meshBasicMaterial color={KAMISHIBAI_STYLE.inkColor} />
      </mesh>
    </group>
  );
};
