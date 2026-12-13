import React, { useEffect, useMemo } from 'react';
import { staticFile, useCurrentFrame } from 'remotion';
import * as THREE from 'three';
import { BackgroundSpec, ThemeTokens } from '../types';
import { seededNoise } from '../styles/StyleBible';
import { getPaperGrainCanvas } from '../utils/paperFinish';
import { useSuspenseResource } from '../utils/suspenseCache';

interface BackgroundRouterProps {
  background: BackgroundSpec;
  theme: ThemeTokens;
}

function timeTint(tod: BackgroundSpec['time_of_day'], baseA: string, baseB: string): [string, string, number] {
  if (tod === 'dawn') return ['#FCE7D2', '#F5C6AA', 1.15];
  if (tod === 'morning') return ['#FFF9EB', '#E8F3EE', 1.25];
  if (tod === 'afternoon') return ['#F4E6CE', '#D9C2A3', 1.05];
  if (tod === 'sunset') return ['#F9C5A2', '#6C5B7B', 0.95];
  if (tod === 'night') return ['#0F172A', '#1E1B4B', 0.68];
  return [baseA, baseB, 1.0];
}

function isLightHex(hex: string): boolean {
  const clean = (hex || '#FFFFFF').replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  const n = parseInt(full, 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return (0.299 * r + 0.587 * g + 0.114 * b) > 135;
}

function makeEnvBackdropTexture(presetId: string, bgTop: string, bgBot: string, accent1: string, accent2: string, tod: string) {
  const w = 540;
  const h = 960;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;

  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, bgTop);
  grad.addColorStop(1, bgBot);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  ctx.save();
  if (presetId === 'bedroom_morning_sun' || presetId === 'morning_terrace') {
    // Crisp sunlit window + diagonal morning shafts + plant silhouette across upper/mid canvas
    const beamGrad = ctx.createLinearGradient(250, 120, 160, 820);
    beamGrad.addColorStop(0, 'rgba(255, 224, 130, 0.55)');
    beamGrad.addColorStop(1, 'rgba(255, 248, 220, 0.08)');
    ctx.fillStyle = beamGrad;
    ctx.beginPath();
    ctx.moveTo(270, 150);
    ctx.lineTo(490, 150);
    ctx.lineTo(400, 840);
    ctx.lineTo(40, 840);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = 'rgba(255, 250, 232, 0.72)';
    ctx.fillRect(280, 145, 200, 265);
    ctx.strokeStyle = 'rgba(42, 48, 66, 0.34)';
    ctx.lineWidth = 7;
    ctx.strokeRect(280, 145, 200, 265);
    ctx.beginPath();
    ctx.moveTo(380, 145);
    ctx.lineTo(380, 410);
    ctx.moveTo(280, 277);
    ctx.lineTo(480, 277);
    ctx.stroke();

    // Soft leaf silhouette in corner
    ctx.fillStyle = `${accent2}44`;
    ctx.beginPath();
    ctx.ellipse(90, 680, 46, 18, -0.4, 0, Math.PI * 2);
    ctx.ellipse(125, 650, 42, 16, -0.9, 0, Math.PI * 2);
    ctx.fill();
  } else if (presetId === 'cafe_counter' || presetId === 'kitchen_counter') {
    // Café floating shelves + ceramic cups + warm pendant light glow
    const glow = ctx.createRadialGradient(270, 190, 15, 270, 190, 230);
    glow.addColorStop(0, `${accent1}38`);
    glow.addColorStop(1, 'transparent');
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = 'rgba(110, 72, 42, 0.34)';
    ctx.fillRect(42, 245, 456, 16);
    ctx.fillRect(42, 395, 456, 16);
    // Cups & canisters on shelves
    ctx.fillStyle = `${accent2}55`;
    ctx.fillRect(78, 192, 42, 53);
    ctx.fillRect(136, 206, 36, 39);
    ctx.fillStyle = `${accent1}55`;
    ctx.fillRect(368, 196, 48, 49);
    ctx.fillRect(310, 342, 54, 53);
    // Warm bokeh lights
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = i % 2 === 0 ? `${accent1}2E` : `${accent2}2E`;
      ctx.beginPath();
      ctx.arc(70 + i * 80, 145 + (i % 2) * 35, 22 + (i % 3) * 8, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (presetId === 'neural_synapse_lab') {
    const darkTheme = !isLightHex(bgTop);
    if (darkTheme) {
      ctx.fillStyle = 'rgba(10, 18, 42, 0.90)';
      ctx.fillRect(0, 0, w, h);
    } else {
      ctx.fillStyle = 'rgba(222, 234, 245, 0.72)';
      ctx.fillRect(0, 0, w, h);
    }
    const nodes = [
      [110, 210], [270, 175], [430, 240], [160, 380], [340, 355], [440, 500], [105, 550], [280, 620],
    ];
    ctx.strokeStyle = darkTheme ? `${accent1}80` : `${accent2}70`;
    ctx.lineWidth = 3;
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        if (Math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1]) < 245) {
          ctx.beginPath();
          ctx.moveTo(nodes[i][0], nodes[i][1]);
          ctx.lineTo(nodes[j][0], nodes[j][1]);
          ctx.stroke();
        }
      }
    }
    for (const [nx, ny] of nodes) {
      ctx.fillStyle = darkTheme ? `${accent2}CC` : `${accent1}B8`;
      ctx.beginPath();
      ctx.arc(nx, ny, 10, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (presetId === 'office_2pm_slump') {
    // Afternoon slump: Venetian blinds window + wall clock + muted shadow stripes
    ctx.fillStyle = 'rgba(42, 54, 78, 0.24)';
    ctx.fillRect(46, 155, 290, 235);
    ctx.fillStyle = 'rgba(255, 250, 235, 0.55)';
    for (let y = 168; y < 380; y += 26) {
      ctx.fillRect(58, y, 266, 13);
    }
    // Wall clock showing ~2:00 PM
    ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
    ctx.strokeStyle = 'rgba(42, 54, 78, 0.45)';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.arc(432, 235, 52, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(432, 235);
    ctx.lineTo(432, 196);
    ctx.moveTo(432, 235);
    ctx.lineTo(462, 252);
    ctx.stroke();
  } else if (presetId === 'cozy_library') {
    ctx.fillStyle = 'rgba(102, 68, 42, 0.22)';
    for (let y = 180; y <= 540; y += 120) {
      ctx.fillRect(36, y, w - 72, 14);
      for (let bx = 56; bx < w - 90; bx += 38) {
        const bh = 68 + ((bx * 7 + y) % 34);
        ctx.fillStyle = (bx / 38) % 3 === 0 ? `${accent1}45` : (bx / 38) % 2 === 0 ? `${accent2}45` : 'rgba(65, 85, 110, 0.32)';
        ctx.fillRect(bx, y - bh, 28, bh);
      }
      ctx.fillStyle = 'rgba(102, 68, 42, 0.28)';
    }
  } else if (presetId === 'minimal_gradient' || presetId === 'abstract_kinetic_mesh') {
    // Editorial Bauhaus arcs & halftone rings so minimal shots stay visually designed
    ctx.fillStyle = `${accent2}24`;
    ctx.beginPath();
    ctx.arc(430, 230, 130, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = `${accent1}38`;
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.arc(105, 340, 95, 0, Math.PI * 2);
    ctx.stroke();
  } else if (presetId === 'city_skyline') {
    ctx.fillStyle = tod === 'night' ? 'rgba(15, 23, 42, 0.92)' : 'rgba(55, 65, 95, 0.20)';
    const heights = [210, 340, 260, 410, 290, 360, 220];
    heights.forEach((bh, idx) => {
      ctx.fillRect(idx * 78, h - 180 - bh, 70, bh + 180);
    });
  } else if (presetId === 'chalkboard_studio') {
    ctx.fillStyle = '#1B2D2A';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 2;
    for (let x = 40; x < w; x += 64) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
  } else if (presetId === 'blueprint_grid' || presetId === 'retro_grid_80s') {
    const darkTheme = !isLightHex(bgTop);
    if (presetId === 'retro_grid_80s' || darkTheme) {
      ctx.fillStyle = presetId === 'blueprint_grid' ? '#0D213F' : '#1E1432';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = `${accent1}38`;
    } else {
      ctx.fillStyle = 'rgba(228, 239, 249, 0.78)';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = `${accent2}36`;
    }
    ctx.lineWidth = 1.6;
    for (let x = 0; x <= w; x += 45) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y <= h; y += 45) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
  } else if (presetId === 'nature_horizon') {
    ctx.fillStyle = `${accent2}2B`;
    ctx.beginPath();
    ctx.moveTo(0, 620);
    ctx.quadraticCurveTo(160, 490, 340, 580);
    ctx.quadraticCurveTo(450, 630, w, 540);
    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    ctx.fill();
  } else if (presetId === 'cosmos_nebula') {
    ctx.fillStyle = '#090D1F';
    ctx.fillRect(0, 0, w, h);
    const neb = ctx.createRadialGradient(270, 340, 20, 270, 340, 340);
    neb.addColorStop(0, `${accent2}44`);
    neb.addColorStop(0.5, `${accent1}22`);
    neb.addColorStop(1, 'transparent');
    ctx.fillStyle = neb;
    ctx.fillRect(0, 0, w, h);
  }
  ctx.restore();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

const DepthPlateBackdrop: React.FC<{ platePath: string; depthPath: string }> = ({ platePath, depthPath }) => {
  const frame = useCurrentFrame();
  const cleanImg = platePath.replace(/^assets\//, '');
  const cleanDep = depthPath.replace(/^assets\//, '');

  const { imgTex, depTex } = useSuspenseResource(`depth:${cleanImg}:${cleanDep}`, async () => {
    const loader = new THREE.TextureLoader();
    const [imgT, depT] = await Promise.all([
      loader.loadAsync(staticFile(cleanImg)),
      cleanDep ? loader.loadAsync(staticFile(cleanDep)) : Promise.resolve(null),
    ]);
    imgT.colorSpace = THREE.SRGBColorSpace;
    return { imgTex: imgT, depTex: depT };
  });

  const swayX = Math.sin(frame * 0.04) * 0.14;
  return (
    <mesh position={[swayX, 0.1, -5.2]}>
      <planeGeometry args={[11, 18, depTex ? 48 : 1, depTex ? 48 : 1]} />
      <meshStandardMaterial
        map={imgTex}
        displacementMap={depTex || undefined}
        displacementScale={depTex ? 0.65 : 0}
        roughness={0.95}
      />
    </mesh>
  );
};

export const BackgroundRouter: React.FC<BackgroundRouterProps> = ({ background, theme }) => {
  const frame = useCurrentFrame();
  const [tA, tB, lightMul] = timeTint(background.time_of_day, theme.bg_primary, theme.bg_secondary);
  const bgTop = background.palette_override?.[0] || tA;
  const bgBot = background.palette_override?.[1] || tB;

  const envTex = useMemo(
    () =>
      makeEnvBackdropTexture(
        background.preset_id,
        bgTop,
        bgBot,
        theme.accent_primary,
        theme.accent_secondary,
        background.time_of_day
      ),
    [background.preset_id, bgTop, bgBot, theme.accent_primary, theme.accent_secondary, background.time_of_day]
  );

  const paperTex = useMemo(() => {
    const g = getPaperGrainCanvas(256);
    const t = new THREE.CanvasTexture(g);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = THREE.RepeatWrapping;
    t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(3, 5);
    t.needsUpdate = true;
    return t;
  }, []);

  useEffect(() => {
    return () => {
      envTex.dispose();
    };
  }, [envTex]);

  const driftX = Math.sin(frame * 0.03) * 0.12;
  const isDark = background.preset_id === 'neural_synapse_lab' || background.preset_id === 'chalkboard_studio' || background.preset_id === 'blueprint_grid' || background.preset_id === 'cosmos_nebula' || background.preset_id === 'retro_grid_80s' || background.time_of_day === 'night';

  return (
    <group>
      <color attach="background" args={[bgTop]} />
      <ambientLight intensity={(isDark ? 0.95 : 0.88) * lightMul} />
      <directionalLight
        position={[2.8, 4.6, 5.2]}
        color="#FFF9EE"
        intensity={1.55 * lightMul}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-bias={-0.0005}
      />
      <directionalLight position={[-3.0, 1.5, 3.0]} color="#DCE2F2" intensity={0.55} />

      {background.bg_type === 'depth_plate_25d' && background.plate_image_path ? (
        <DepthPlateBackdrop platePath={background.plate_image_path} depthPath={background.depth_map_path || ''} />
      ) : (
        <mesh position={[driftX * 0.25, 0.16, -5.2]} receiveShadow>
          <planeGeometry args={[4.8, 8.6]} />
          <meshStandardMaterial
            map={envTex}
            roughness={0.96}
          />
        </mesh>
      )}

      {/* Subtle mid-plane parallax architectural accents tailored to preset */}
      {background.preset_id === 'kamishibai_diorama' && (
        <group position={[driftX * 0.6, 0, -2.2]}>
          <mesh position={[-2.15, -0.1, 0]} rotation={[0, 0.05, -0.04]} castShadow receiveShadow>
            <boxGeometry args={[1.5, 4.4, 0.04]} />
            <meshStandardMaterial map={paperTex} color={theme.bg_secondary} roughness={0.95} />
          </mesh>
          <mesh position={[2.2, 0.05, -0.3]} rotation={[0, -0.05, 0.04]} castShadow receiveShadow>
            <boxGeometry args={[1.6, 4.2, 0.04]} />
            <meshStandardMaterial map={paperTex} color={theme.bg_secondary} roughness={0.95} />
          </mesh>
        </group>
      )}

      {/* Ambient Living Motion Particles / Steam / Rain / Sunbeams ("Something moves inside every frame") */}
      {background.ambient_motion !== 'none' && (
        <group position={[0, 0, -1.5]}>
          {Array.from({ length: 12 }).map((_, i) => {
            const seed = i + 1;
            const bx = (seededNoise(seed * 7.3) - 0.5) * 4.4;
            const speed = 0.015 + seededNoise(seed * 13.1) * 0.025;
            const phase = seededNoise(seed * 29.7) * 6.0;
            const by =
              background.ambient_motion === 'rain_streaks'
                ? 2.8 - ((frame * 0.18 + phase) % 5.6)
                : background.ambient_motion === 'steam_rise'
                  ? -1.2 + ((frame * 0.03 + phase) % 3.4)
                  : (seededNoise(seed * 19.3) - 0.5) * 4.0 + Math.sin(frame * speed + phase) * 0.35;
            const sx = background.ambient_motion === 'rain_streaks' ? 0.015 : 0.045 + seededNoise(seed * 3.1) * 0.04;
            const sy = background.ambient_motion === 'rain_streaks' ? 0.28 : sx;
            const col = i % 3 === 0 ? theme.accent_primary : i % 2 === 0 ? theme.accent_secondary : '#FFFFFF';
            return (
              <mesh key={i} position={[bx + driftX, by, (i % 3) * -0.4]}>
                <planeGeometry args={[sx, sy]} />
                <meshBasicMaterial color={col} transparent opacity={background.ambient_motion === 'steam_rise' ? 0.28 : 0.42} />
              </mesh>
            );
          })}
        </group>
      )}

      {/* Subtle grounded stage floor */}
      <mesh position={[0, -1.82, -0.8]} receiveShadow>
        <boxGeometry args={[12, 0.22, 10]} />
        <meshStandardMaterial
          map={theme.paper_grain > 0.08 ? paperTex : undefined}
          color={bgBot}
          roughness={0.96}
        />
      </mesh>
    </group>
  );
};
