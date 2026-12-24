import React, { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { AnimatedBackground, ParallaxLayer } from './ParallaxLayer';
import type { ThreeEnvironmentSpec } from './types';

function createPaintedBuildingTexture(baseColor: string, accentColor: string, seed: number): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 512;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const g = ctx.createLinearGradient(0, 0, 0, 512);
    g.addColorStop(0, baseColor);
    g.addColorStop(1, '#121528');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 256, 512);

    for (let b = 0; b < 14; b++) {
      ctx.fillStyle = b % 2 === 0 ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.08)';
      ctx.fillRect((b * 23 + seed * 11) % 256, 0, 18, 512);
    }

    ctx.strokeStyle = 'rgba(12, 16, 28, 0.42)';
    ctx.lineWidth = 4;
    ctx.strokeRect(4, 4, 248, 504);

    for (let r = 0; r < 10; r++) {
      for (let c = 0; c < 4; c++) {
        const hash = (r * 13 + c * 7 + seed * 5) % 11;
        if (hash < 3) continue;
        ctx.fillStyle = hash % 3 === 0 ? accentColor : hash % 2 === 0 ? '#FFE2A8' : '#7CE7F5';
        ctx.globalAlpha = hash > 7 ? 0.92 : 0.45;
        ctx.fillRect(22 + c * 56, 28 + r * 44, 36, 22);
      }
    }
    ctx.globalAlpha = 1;
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createHoloCodeScreenTexture(lines: string[], visibleLinesRatio: number): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 640;
  canvas.height = 420;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.fillStyle = 'rgba(14, 18, 36, 0.92)';
    ctx.fillRect(0, 0, 640, 420);

    // Outer cyan/violet border
    ctx.strokeStyle = '#55B8C8';
    ctx.lineWidth = 6;
    ctx.strokeRect(6, 6, 628, 408);

    // Window header dots
    ctx.fillStyle = '#1D2545';
    ctx.fillRect(10, 10, 620, 46);
    ['#FF6B81', '#FFB86C', '#47C992'].forEach((col, i) => {
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.arc(36 + i * 24, 33, 8, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.fillStyle = '#9AA4B2';
    ctx.font = '600 18px monospace';
    ctx.fillText('future-city-core.ts — LIVE SYSTEM', 120, 39);

    const maxLines = Math.max(1, Math.ceil(lines.length * visibleLinesRatio));
    ctx.font = '600 22px monospace';
    lines.slice(0, maxLines).forEach((ln, idx) => {
      const y = 96 + idx * 42;
      ctx.fillStyle = idx % 3 === 0 ? '#55B8C8' : idx % 3 === 1 ? '#C7BFFF' : '#47C992';
      ctx.fillText(ln, 28, y);
    });

    // Animated architecture mini-graph bar at bottom
    ctx.fillStyle = 'rgba(85,184,200,0.18)';
    ctx.fillRect(28, 338, 584, 52);
    for (let b = 0; b < 14; b++) {
      const bh = 14 + ((b * 19 + Math.round(visibleLinesRatio * 20)) % 32);
      ctx.fillStyle = b % 2 === 0 ? '#8B7CFF' : '#55B8C8';
      ctx.fillRect(42 + b * 40, 384 - bh, 24, bh);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * ThreeDEnvironment (Upgraded M10.1 — 6 Distinct Scene-Specific 3D Worlds).
 * Every preset has unique architecture, foreground parallax elements, lower-frame visual interest,
 * reflections, and animated objects while adhering to the purple/cyan cinematic Style Bible.
 */
export const ThreeDEnvironment: React.FC<{
  spec?: ThreeEnvironmentSpec;
}> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const t = frame / fps;
  const progress = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));

  const preset = spec?.preset ?? 'CITY_BOULEVARD_TRACK';
  const buildingPalette =
    spec?.buildingColors && spec.buildingColors.length >= 3
      ? spec.buildingColors
      : ['#36417A', '#4B3A7D', '#2A5975', '#68407D', '#2D486E'];
  const accentPalette =
    spec?.accentColors && spec.accentColors.length >= 2
      ? spec.accentColors
      : ['#55B8C8', '#8B7CFF', '#FFB86C', '#47C992'];

  const textures = useMemo(
    () =>
      buildingPalette.map((col, idx) =>
        createPaintedBuildingTexture(col, accentPalette[idx % accentPalette.length], idx + 1),
      ),
    [buildingPalette, accentPalette],
  );

  const codeLines = spec?.holoCodeLines ?? [
    'async function launchCityAI() {',
    '  const grid = await connectNodes(4096);',
    '  const flow = optimizeTraffic(grid);',
    '  renderHologram({ energy: "100%" });',
    '  return Status.DEPLOYED_OK;',
    '}',
  ];
  const codeRatio = Math.round(interpolate(progress, [0, 0.85], [0.2, 1], { extrapolateRight: 'clamp' }) * 12) / 12;
  const codeTex = useMemo(
    () => (preset === 'HOLO_WORKSPACE_OTS' ? createHoloCodeScreenTexture(codeLines, codeRatio) : null),
    [preset, codeLines, codeRatio],
  );

  useEffect(() => {
    return () => {
      textures.forEach((tx) => tx.dispose());
      codeTex?.dispose();
    };
  }, [textures, codeTex]);

  // ==================== PRESET 0A: MORNING_APARTMENT_WINDOW ====================
  if (preset === 'MORNING_APARTMENT_WINDOW') {
    const curtainSway = Math.sin(t * 1.1) * 0.14;
    return (
      <group>
        <AnimatedBackground spec={spec} />
        <ParallaxLayer depthZ={-19} speed={0.1} color="#282352" accentColor="#FFB86C" towerCount={9} />

        {/* Cozy warm apartment floor */}
        <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[14, 14]} />
          <meshStandardMaterial color="#231F3D" roughness={0.55} metalness={0.15} />
        </mesh>

        {/* Panoramic sunrise window frame */}
        {[-3.4, 3.4].map((wx, i) => (
          <mesh key={i} position={[wx, 3.0, -3.2]}>
            <boxGeometry args={[0.9, 6.8, 0.35]} />
            <meshStandardMaterial color="#1C1B36" roughness={0.6} />
          </mesh>
        ))}
        <mesh position={[0, 0.55, -3.2]}>
          <boxGeometry args={[7.8, 1.1, 0.4]} />
          <meshStandardMaterial color="#242244" roughness={0.55} />
        </mesh>
        <mesh position={[0, 1.12, -3.15]}>
          <boxGeometry args={[7.4, 0.08, 0.45]} />
          <meshBasicMaterial color="#FFB86C" />
        </mesh>

        {/* Gently swaying translucent sunrise curtains */}
        <mesh position={[-2.65 + curtainSway * 0.5, 3.3, -2.85]} rotation={[0, 0, curtainSway * 0.18]}>
          <planeGeometry args={[1.15, 5.4]} />
          <meshStandardMaterial color="#8B7CFF" transparent opacity={0.28} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[2.65 - curtainSway * 0.5, 3.3, -2.85]} rotation={[0, 0, -curtainSway * 0.18]}>
          <planeGeometry args={[1.15, 5.4]} />
          <meshStandardMaterial color="#8B7CFF" transparent opacity={0.28} side={THREE.DoubleSide} />
        </mesh>

        {/* Foreground warm bedside/window desk filling lower third cleanly */}
        <group position={[0, 0, 2.75]}>
          <mesh position={[0, 0.72, 0]}>
            <boxGeometry args={[4.6, 0.12, 1.3]} />
            <meshStandardMaterial color="#2B2447" roughness={0.4} metalness={0.25} />
          </mesh>
          <mesh position={[0, 0.79, -0.62]}>
            <boxGeometry args={[4.4, 0.04, 0.05]} />
            <meshBasicMaterial color="#FFB86C" />
          </mesh>
          {/* Glowing futuristic alarm clock & desk plant */}
          <mesh position={[-1.2, 0.94, 0]}>
            <boxGeometry args={[0.56, 0.3, 0.22]} />
            <meshBasicMaterial color="#55B8C8" />
          </mesh>
          <mesh position={[1.3, 1.0, 0]}>
            <cylinderGeometry args={[0.18, 0.14, 0.42, 10]} />
            <meshStandardMaterial color="#47C992" roughness={0.6} />
          </mesh>
        </group>
      </group>
    );
  }

  // ==================== PRESET 0B: OFFICE_DESK_SITTING ====================
  if (preset === 'OFFICE_DESK_SITTING') {
    return (
      <group>
        <AnimatedBackground spec={spec} />
        <ParallaxLayer depthZ={-18} speed={0.12} color="#1E234A" accentColor="#55B8C8" towerCount={9} />

        {/* Modern studio floor */}
        <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[16, 16]} />
          <meshStandardMaterial color="#171C33" roughness={0.35} metalness={0.4} />
        </mesh>

        {/* Ergonomic futuristic office chair aligned right behind seated Minh */}
        <group position={[0, 0, 0.85]}>
          <mesh position={[0, 1.35, -0.15]}>
            <boxGeometry args={[1.25, 1.65, 0.18]} />
            <meshStandardMaterial color="#232B4A" roughness={0.4} metalness={0.4} />
          </mesh>
          <mesh position={[0, 2.2, -0.15]}>
            <boxGeometry args={[0.85, 0.12, 0.16]} />
            <meshBasicMaterial color="#8B7CFF" />
          </mesh>
          <mesh position={[0, 0.55, 0.15]}>
            <boxGeometry args={[1.25, 0.16, 0.95]} />
            <meshStandardMaterial color="#1D243F" roughness={0.45} />
          </mesh>
        </group>

        {/* Glowing Foreground Workstation Desk & Dual Floating Side Monitors */}
        <group position={[0, 0, 2.15]}>
          <mesh position={[0, 0.92, 0]}>
            <boxGeometry args={[5.4, 0.12, 1.65]} />
            <meshStandardMaterial color="#1E2644" roughness={0.28} metalness={0.55} />
          </mesh>
          <mesh position={[0, 0.99, -0.8]}>
            <boxGeometry args={[5.2, 0.05, 0.06]} />
            <meshBasicMaterial color="#55B8C8" />
          </mesh>
          {/* Floating translucent telemetry side-panels framing desk */}
          <mesh position={[-2.15, 2.15, -0.7]} rotation={[0, 0.36, 0]}>
            <planeGeometry args={[1.4, 1.1]} />
            <meshBasicMaterial color="#55B8C8" transparent opacity={0.22} side={THREE.DoubleSide} />
          </mesh>
          <mesh position={[2.15, 2.15, -0.7]} rotation={[0, -0.36, 0]}>
            <planeGeometry args={[1.4, 1.1]} />
            <meshBasicMaterial color="#8B7CFF" transparent opacity={0.22} side={THREE.DoubleSide} />
          </mesh>
          {/* Glowing mechanical keyboard & mug on desk */}
          <mesh position={[0, 1.0, -0.1]}>
            <boxGeometry args={[1.15, 0.05, 0.38]} />
            <meshBasicMaterial color="#8B7CFF" transparent opacity={0.65} />
          </mesh>
          <mesh position={[1.45, 1.14, 0.05]}>
            <cylinderGeometry args={[0.14, 0.13, 0.32, 12]} />
            <meshStandardMaterial color="#FFB86C" roughness={0.35} />
          </mesh>
        </group>
      </group>
    );
  }

  // ==================== PRESET 1: SKY_STATION_PLATFORM ====================
  if (preset === 'SKY_STATION_PLATFORM') {
    const trainSlideX = interpolate(progress, [0, 1], [-11, 8.5]);
    return (
      <group>
        <AnimatedBackground spec={spec} />
        <ParallaxLayer depthZ={-20} speed={0.14} color="#24224E" accentColor={accentPalette[0]} towerCount={10} />

        {/* Glossy futuristic platform deck filling lower frame cleanly */}
        <mesh position={[0, -0.05, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[20, 28]} />
          <meshStandardMaterial color="#1E2542" roughness={0.28} metalness={0.45} />
        </mesh>
        {/* Glowing platform safety chevron strips in lower third */}
        {[-1.4, -0.2, 1.0, 2.2, 3.4, 4.6].map((z, i) => (
          <mesh key={i} position={[0, 0.01, z]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.4, 0.14]} />
            <meshBasicMaterial color={i % 2 === 0 ? '#55B8C8' : '#8B7CFF'} transparent opacity={0.65} />
          </mesh>
        ))}

        {/* Curved futuristic station canopy ribs overhead */}
        {[-6, -2.5, 1.0, 4.5].map((z, idx) => (
          <group key={idx} position={[0, 0, z]}>
            <mesh position={[-3.4, 2.9, 0]} rotation={[0, 0, -0.14]}>
              <boxGeometry args={[0.26, 6.0, 0.35]} />
              <meshStandardMaterial color="#2C365E" roughness={0.4} metalness={0.5} />
            </mesh>
            <mesh position={[3.4, 2.9, 0]} rotation={[0, 0, 0.14]}>
              <boxGeometry args={[0.26, 6.0, 0.35]} />
              <meshStandardMaterial color="#2C365E" roughness={0.4} metalness={0.5} />
            </mesh>
            <mesh position={[0, 5.75, 0]}>
              <boxGeometry args={[6.4, 0.2, 0.32]} />
              <meshBasicMaterial color={idx % 2 === 0 ? '#8B7CFF' : '#55B8C8'} />
            </mesh>
          </group>
        ))}

        {/* Arriving sleek bullet hover-train right behind platform glass */}
        <group position={[trainSlideX, 1.35, -3.2]}>
          {[-3.2, 0, 3.2].map((ox, ci) => (
            <group key={ci} position={[ox, 0, 0]}>
              <mesh>
                <boxGeometry args={[2.9, 1.35, 1.2]} />
                <meshStandardMaterial color="#DCE6F7" roughness={0.3} metalness={0.35} />
              </mesh>
              <mesh position={[0, 0.18, 0.62]}>
                <boxGeometry args={[2.45, 0.42, 0.05]} />
                <meshBasicMaterial color="#55B8C8" />
              </mesh>
              <mesh position={[0, -0.58, 0.62]}>
                <boxGeometry args={[2.6, 0.12, 0.05]} />
                <meshBasicMaterial color="#8B7CFF" />
              </mesh>
            </group>
          ))}
        </group>

        {/* Foreground illuminated safety bollards (gives crisp lower-frame depth) */}
        {[-1.7, 1.7].map((bx, i) => (
          <group key={i} position={[bx, 0, 4.2]}>
            <mesh position={[0, 0.48, 0]}>
              <cylinderGeometry args={[0.09, 0.11, 0.96, 12]} />
              <meshStandardMaterial color="#283254" roughness={0.4} metalness={0.5} />
            </mesh>
            <mesh position={[0, 0.98, 0]}>
              <sphereGeometry args={[0.11, 10, 10]} />
              <meshBasicMaterial color={i === 0 ? '#55B8C8' : '#FFB86C'} />
            </mesh>
          </group>
        ))}
      </group>
    );
  }

  // ==================== PRESET 2: CYBER_CAFE_TERRACE ====================
  if (preset === 'CYBER_CAFE_TERRACE') {
    return (
      <group>
        <AnimatedBackground spec={spec} />
        <ParallaxLayer depthZ={-18} speed={0.12} color="#26204C" accentColor="#FFB86C" towerCount={11} />

        {/* Distant painted skyline towers */}
        {[-5.5, -2.6, 2.8, 5.6].map((x, idx) => (
          <mesh key={idx} position={[x, 3.8 + (idx % 2) * 1.4, -10.5 - (idx % 2) * 2]}>
            <boxGeometry args={[2.3, 9.5, 2.3]} />
            <meshStandardMaterial map={textures[idx % textures.length]} roughness={0.75} />
          </mesh>
        ))}

        {/* Warm wooden/obsidian rooftop terrace deck */}
        <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[14, 12]} />
          <meshStandardMaterial color="#251E3C" roughness={0.55} metalness={0.2} />
        </mesh>

        {/* Glowing glass balustrade behind character */}
        <mesh position={[0, 0.8, -2.4]}>
          <boxGeometry args={[12, 1.5, 0.08]} />
          <meshStandardMaterial color="#55B8C8" transparent opacity={0.22} roughness={0.1} metalness={0.7} />
        </mesh>
        <mesh position={[0, 1.58, -2.4]}>
          <boxGeometry args={[12, 0.1, 0.14]} />
          <meshBasicMaterial color="#FFB86C" />
        </mesh>

        {/* Foreground Cafe Table filling lower-frame storytelling zone cleanly! */}
        <group position={[0.25, 0, 2.65]}>
          <mesh position={[0, 0.96, 0]}>
            <cylinderGeometry args={[1.35, 1.25, 0.12, 24]} />
            <meshStandardMaterial color="#2E264A" roughness={0.35} metalness={0.35} />
          </mesh>
          <mesh position={[0, 1.03, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[1.28, 0.03, 8, 32]} />
            <meshBasicMaterial color="#FFB86C" />
          </mesh>
          <mesh position={[0, 0.45, 0]}>
            <cylinderGeometry args={[0.14, 0.24, 0.9, 12]} />
            <meshStandardMaterial color="#1C223A" roughness={0.4} metalness={0.5} />
          </mesh>
          {/* Glowing tablet on cafe table */}
          <mesh position={[-0.45, 1.06, -0.15]} rotation={[-0.08, 0.25, 0]}>
            <boxGeometry args={[0.62, 0.04, 0.42]} />
            <meshBasicMaterial color="#55B8C8" />
          </mesh>
        </group>

        {/* Hanging warm amber cafe lanterns overhead */}
        {[-2.1, -0.7, 0.7, 2.1].map((lx, idx) => (
          <group key={idx} position={[lx, 4.1 + Math.sin(t * 1.4 + idx) * 0.04, -0.8]}>
            <mesh position={[0, 0.65, 0]}>
              <cylinderGeometry args={[0.02, 0.02, 1.3, 6]} />
              <meshBasicMaterial color="#3A4266" />
            </mesh>
            <mesh>
              <sphereGeometry args={[0.22, 14, 14]} />
              <meshBasicMaterial color={idx % 2 === 0 ? '#FFB86C' : '#FFE0A3'} />
            </mesh>
          </group>
        ))}
      </group>
    );
  }

  // ==================== PRESET 3: HOLO_WORKSPACE_OTS (Over-The-Shoulder) ====================
  if (preset === 'HOLO_WORKSPACE_OTS') {
    return (
      <group>
        <AnimatedBackground spec={spec} />

        {/* Sleek dark tech-lab floor & glowing workspace desk in lower third */}
        <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[18, 18]} />
          <meshStandardMaterial color="#15192E" roughness={0.3} metalness={0.5} />
        </mesh>
        {/* Holographic desk surface */}
        <mesh position={[0.2, 0.95, -0.6]}>
          <boxGeometry args={[6.4, 0.12, 2.6]} />
          <meshStandardMaterial color="#1F2848" roughness={0.25} metalness={0.6} />
        </mesh>
        <mesh position={[0.2, 1.02, 0.68]}>
          <boxGeometry args={[6.2, 0.05, 0.06]} />
          <meshBasicMaterial color="#55B8C8" />
        </mesh>

        {/* Main Curved Floating 3D Holographic Code Screen right in front of Minh! */}
        <group position={[0.55, 2.25, -2.0]} rotation={[0, -0.18, 0]}>
          <mesh>
            <planeGeometry args={[3.7, 2.45]} />
            <meshBasicMaterial map={codeTex ?? undefined} transparent opacity={0.96} />
          </mesh>
          {/* Side telemetry wing screen */}
          <mesh position={[2.45, 0.1, 0.45]} rotation={[0, -0.42, 0]}>
            <planeGeometry args={[1.45, 1.85]} />
            <meshBasicMaterial color="#8B7CFF" transparent opacity={0.24} />
          </mesh>
          <mesh position={[-2.35, 0.1, 0.35]} rotation={[0, 0.38, 0]}>
            <planeGeometry args={[1.25, 1.65]} />
            <meshBasicMaterial color="#55B8C8" transparent opacity={0.2} />
          </mesh>
        </group>

        {/* Background futuristic glass window mullions overlooking glowing city */}
        {[-4.2, -1.4, 1.4, 4.2].map((wx, i) => (
          <mesh key={i} position={[wx, 3.2, -7.5]}>
            <boxGeometry args={[0.16, 7.5, 0.16]} />
            <meshStandardMaterial color="#252E52" roughness={0.4} metalness={0.5} />
          </mesh>
        ))}
        <ParallaxLayer depthZ={-15} speed={0.1} color="#202247" accentColor="#8B7CFF" towerCount={8} />
      </group>
    );
  }

  // ==================== PRESET 4: DATA_NEXUS_CORE (Low-Angle Discovery) ====================
  if (preset === 'DATA_NEXUS_CORE') {
    return (
      <group>
        <AnimatedBackground spec={spec} />

        {/* Glowing circular hologram atrium floor filling lower third */}
        <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[20, 20]} />
          <meshStandardMaterial color="#13162D" roughness={0.25} metalness={0.55} />
        </mesh>
        {[1.4, 2.4, 3.6, 5.0].map((r, i) => (
          <mesh key={i} position={[0, 0.03, 0.5]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[r - 0.06, r, 48]} />
            <meshBasicMaterial color={i % 2 === 0 ? '#55B8C8' : '#8B7CFF'} transparent opacity={0.7} />
          </mesh>
        ))}

        {/* Rotating giant 3D AI Holographic Nexus Rings towering above */}
        <group position={[0, 3.6, -2.6]}>
          <mesh rotation={[t * 0.45, t * 0.65, 0]}>
            <torusGeometry args={[2.3, 0.08, 12, 48]} />
            <meshBasicMaterial color="#55B8C8" />
          </mesh>
          <mesh rotation={[-t * 0.35, t * 0.5, Math.PI / 4]}>
            <torusGeometry args={[1.75, 0.07, 12, 48]} />
            <meshBasicMaterial color="#8B7CFF" />
          </mesh>
          <mesh rotation={[t * 0.8, -t * 0.7, 0]}>
            <icosahedronGeometry args={[0.72, 0]} />
            <meshStandardMaterial
              color="#7CE7F5"
              emissive="#8B7CFF"
              emissiveIntensity={0.85}
              wireframe
            />
          </mesh>
        </group>

        {/* Illuminated architecture monolith pillars framing left & right */}
        {[-3.4, 3.4].map((px, i) => (
          <group key={i} position={[px, 3.5, -3.5]}>
            <mesh>
              <boxGeometry args={[0.85, 8.5, 0.85]} />
              <meshStandardMaterial color="#21284D" roughness={0.4} metalness={0.45} />
            </mesh>
            <mesh position={[px < 0 ? 0.44 : -0.44, 0, 0]}>
              <boxGeometry args={[0.06, 7.6, 0.22]} />
              <meshBasicMaterial color={i === 0 ? '#55B8C8' : '#8B7CFF'} />
            </mesh>
          </group>
        ))}
      </group>
    );
  }

  // ==================== PRESET 5: SKYLINE_OVERLOOK_NIGHT (Panoramic Finale) ====================
  if (preset === 'SKYLINE_OVERLOOK_NIGHT' || preset === 'ROOFTOP_SUNSET') {
    return (
      <group>
        <AnimatedBackground spec={spec} />
        <ParallaxLayer depthZ={-21} speed={0.16} color="#1F1F48" accentColor="#8B7CFF" towerCount={11} />

        {/* Shimmering reflective cyber-canal & mirrored skyline reflection below */}
        <mesh position={[0, -0.1, -9]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[28, 22]} />
          <meshStandardMaterial color="#121A38" roughness={0.16} metalness={0.78} />
        </mesh>

        {/* Panoramic painted towers + vertical reflection bands on water */}
        {[-6.2, -3.4, -0.4, 2.8, 5.8].map((x, idx) => {
          const h = 7.4 + (idx % 3) * 2.2;
          const acc = accentPalette[idx % accentPalette.length];
          return (
            <group key={idx} position={[x, 0, -11.5 - (idx % 2) * 2.5]}>
              <mesh position={[0, h / 2, 0]}>
                <boxGeometry args={[2.4, h, 2.4]} />
                <meshStandardMaterial map={textures[idx % textures.length]} roughness={0.72} />
              </mesh>
              <mesh position={[0, h + 0.1, 0]}>
                <boxGeometry args={[2.2, 0.14, 2.2]} />
                <meshBasicMaterial color={acc} />
              </mesh>
              {/* Soft shimmering reflection strip on water */}
              <mesh position={[0, 0.02, 4.2]} rotation={[-Math.PI / 2, 0, 0]}>
                <planeGeometry args={[1.1, 4.8]} />
                <meshBasicMaterial color={acc} transparent opacity={0.18} />
              </mesh>
            </group>
          );
        })}

        {/* Elevated Rooftop Overlook Platform & Glowing Glass Parapet in foreground */}
        <mesh position={[0, 0, 2.2]}>
          <boxGeometry args={[10, 0.25, 6.2]} />
          <meshStandardMaterial color="#212845" roughness={0.42} metalness={0.35} />
        </mesh>
        <mesh position={[0, 0.62, -0.8]}>
          <boxGeometry args={[10, 1.0, 0.08]} />
          <meshStandardMaterial color="#55B8C8" transparent opacity={0.22} roughness={0.1} metalness={0.6} />
        </mesh>
        <mesh position={[0, 1.15, -0.8]}>
          <boxGeometry args={[10, 0.1, 0.14]} />
          <meshBasicMaterial color="#55B8C8" />
        </mesh>
      </group>
    );
  }

  // ==================== PRESET 6 (DEFAULT): CITY_BOULEVARD_TRACK ====================
  const fgPillarX = interpolate(progress, [0, 1], [3.6, -4.4]);
  return (
    <group>
      <AnimatedBackground spec={spec} />
      <ParallaxLayer depthZ={-19.5} speed={0.2} color="#23244C" accentColor={accentPalette[0]} towerCount={9} />

      {/* Reflective futuristic boulevard */}
      <mesh position={[0, -0.1, -6]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[20, 34]} />
        <meshStandardMaterial color="#181F38" roughness={0.28} metalness={0.48} />
      </mesh>
      <mesh position={[0, 0.02, -3.5]}>
        <boxGeometry args={[4.8, 0.08, 28]} />
        <meshStandardMaterial color="#232C4A" roughness={0.38} metalness={0.38} />
      </mesh>

      {/* Luminous futuristic crosswalk bars filling the lower-frame road */}
      {[3.8, 2.6, 1.4, -0.4, -2.0].map((z, idx) => (
        <mesh key={idx} position={[0, 0.07, z]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[3.4, 0.24]} />
          <meshBasicMaterial color={idx % 2 === 0 ? '#55B8C8' : '#8B7CFF'} transparent opacity={0.52} />
        </mesh>
      ))}
      <mesh position={[-2.35, 0.08, -3.5]}>
        <boxGeometry args={[0.1, 0.06, 28]} />
        <meshBasicMaterial color={accentPalette[0]} />
      </mesh>
      <mesh position={[2.35, 0.08, -3.5]}>
        <boxGeometry args={[0.1, 0.06, 28]} />
        <meshBasicMaterial color={accentPalette[1]} />
      </mesh>

      {/* Elevated monorail viaduct */}
      <group position={[0, 4.4, -7.8]}>
        <mesh>
          <boxGeometry args={[24, 0.42, 0.85]} />
          <meshStandardMaterial color="#202844" roughness={0.55} metalness={0.35} />
        </mesh>
        <mesh position={[0, 0.24, 0.44]}>
          <boxGeometry args={[24, 0.08, 0.06]} />
          <meshBasicMaterial color={accentPalette[0]} />
        </mesh>
      </group>

      {/* Painted buildings flanking boulevard */}
      {[
        { x: -4.4, z: -2.0, w: 2.6, h: 7.6, d: 2.6, t: 0, a: 0 },
        { x: -4.7, z: -6.0, w: 2.9, h: 10.0, d: 2.8, t: 1, a: 1 },
        { x: -4.4, z: -10.5, w: 3.1, h: 11.8, d: 3.0, t: 2, a: 2 },
        { x: 4.4, z: -1.8, w: 2.6, h: 7.0, d: 2.6, t: 3, a: 1 },
        { x: 4.7, z: -5.8, w: 3.0, h: 10.4, d: 2.8, t: 4, a: 0 },
        { x: 4.5, z: -10.2, w: 3.0, h: 12.2, d: 3.0, t: 0, a: 3 },
      ].map((b, idx) => (
        <group key={idx} position={[b.x, b.h / 2, b.z]}>
          <mesh>
            <boxGeometry args={[b.w, b.h, b.d]} />
            <meshStandardMaterial map={textures[b.t % textures.length]} roughness={0.72} metalness={0.14} />
          </mesh>
          <mesh position={[0, b.h / 2 + 0.08, 0]}>
            <boxGeometry args={[b.w * 0.92, 0.14, b.d * 0.92]} />
            <meshBasicMaterial color={accentPalette[b.a % accentPalette.length]} />
          </mesh>
          <mesh position={[b.x < 0 ? b.w / 2 + 0.16 : -b.w / 2 - 0.16, 0.4, b.d * 0.18]}>
            <boxGeometry args={[0.12, 1.9, 0.72]} />
            <meshBasicMaterial color={accentPalette[b.a % accentPalette.length]} />
          </mesh>
        </group>
      ))}

      {/* Foreground passing neon glass pillar for genuine depth parallax during tracking shots! */}
      {spec?.showForegroundElements !== false && (
        <group position={[fgPillarX, 2.2, 3.8]}>
          <mesh>
            <boxGeometry args={[0.28, 5.2, 0.28]} />
            <meshStandardMaterial color="#181D36" transparent opacity={0.62} roughness={0.2} metalness={0.6} />
          </mesh>
          <mesh position={[0, 0, 0.15]}>
            <boxGeometry args={[0.06, 4.8, 0.04]} />
            <meshBasicMaterial color="#55B8C8" transparent opacity={0.75} />
          </mesh>
        </group>
      )}
    </group>
  );
};
