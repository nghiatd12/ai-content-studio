import React, { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { ThreeEnvironmentSpec } from './types';

function createPaintedSkyTexture(top: string, mid: string, horizon: string): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createLinearGradient(0, 0, 0, 512);
    grad.addColorStop(0, top);
    grad.addColorStop(0.54, mid);
    grad.addColorStop(1, horizon);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 512);

    // Soft painted brush strokes in sky
    for (let i = 0; i < 28; i++) {
      const y = 70 + (i * 15) % 340;
      const x = (i * 97) % 512;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(255,255,255,0.045)' : 'rgba(255,196,140,0.05)';
      ctx.beginPath();
      ctx.ellipse(x, y, 120 + (i % 4) * 35, 16 + (i % 3) * 6, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    // Subtle stars near upper sky
    for (let s = 0; s < 55; s++) {
      const sx = (s * 73 + 19) % 512;
      const sy = (s * 41 + 11) % 210;
      ctx.fillStyle = 'rgba(255,255,255,0.65)';
      ctx.fillRect(sx, sy, s % 3 === 0 ? 2.5 : 1.5, s % 3 === 0 ? 2.5 : 1.5);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * AnimatedBackground — painted atmospheric gradient backdrop + glowing sun/moon + drifting stylized clouds.
 */
export const AnimatedBackground: React.FC<{
  spec?: ThreeEnvironmentSpec;
}> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const top = spec?.skyTopColor ?? '#121738';
  const mid = spec?.skyMidColor ?? '#342663';
  const horizon = spec?.skyHorizonColor ?? '#F59F76';
  const orbColor = spec?.sunOrMoonColor ?? '#FFD28A';

  const skyTex = useMemo(() => createPaintedSkyTexture(top, mid, horizon), [top, mid, horizon]);

  useEffect(() => {
    return () => {
      skyTex.dispose();
    };
  }, [skyTex]);

  return (
    <group>
      {/* Distant painted sky wall */}
      <mesh position={[0, 7.5, -28]}>
        <planeGeometry args={[52, 34]} />
        <meshBasicMaterial map={skyTex} fog={false} />
      </mesh>

      {/* Luminous painted sun / futuristic moon */}
      <group position={[2.2, 7.2, -23]}>
        <mesh>
          <circleGeometry args={[2.35, 36]} />
          <meshBasicMaterial color={orbColor} fog={false} />
        </mesh>
        <mesh position={[0, 0, -0.1]}>
          <circleGeometry args={[3.8, 36]} />
          <meshBasicMaterial color={orbColor} transparent opacity={0.22} fog={false} />
        </mesh>
      </group>

      {/* Drifting painted stylized cloud ribbons */}
      {[-8, -2, 4.5, 10].map((baseX, idx) => {
        const driftX = ((baseX + t * (0.28 + idx * 0.06) + 16) % 32) - 16;
        const cy = 6.0 + (idx % 3) * 1.45;
        return (
          <group key={idx} position={[driftX, cy, -21 + idx * 0.4]}>
            <mesh>
              <boxGeometry args={[4.4 + (idx % 2) * 1.2, 0.52, 0.2]} />
              <meshBasicMaterial color="#FFE1C4" transparent opacity={0.24} fog={false} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

/**
 * ParallaxLayer — depth-sorted painted midground silhouettes in 3D space that glide at controlled depth parallax.
 */
export const ParallaxLayer: React.FC<{
  depthZ: number;
  speed?: number;
  color?: string;
  accentColor?: string;
  towerCount?: number;
}> = ({ depthZ, speed = 0.22, color = '#24234A', accentColor = '#55B8C8', towerCount = 9 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const shiftX = Math.sin((frame / fps) * speed) * 0.65;

  const towers = useMemo(() => {
    return Array.from({ length: towerCount }).map((_, idx) => {
      const spread = (idx - (towerCount - 1) / 2) * 2.85;
      const h = 4.5 + ((idx * 17) % 7) * 1.15;
      const w = 1.6 + (idx % 3) * 0.45;
      return { x: spread, h, w, idx };
    });
  }, [towerCount]);

  return (
    <group position={[shiftX, 0, depthZ]}>
      {towers.map((tw) => (
        <group key={tw.idx} position={[tw.x, tw.h / 2 - 0.5, 0]}>
          <mesh>
            <boxGeometry args={[tw.w, tw.h, 0.6]} />
            <meshStandardMaterial color={color} roughness={0.85} metalness={0.1} />
          </mesh>
          {/* Glowing spire crown */}
          <mesh position={[0, tw.h / 2 + 0.14, 0.32]}>
            <boxGeometry args={[tw.w * 0.72, 0.12, 0.08]} />
            <meshBasicMaterial color={accentColor} />
          </mesh>
        </group>
      ))}
    </group>
  );
};
