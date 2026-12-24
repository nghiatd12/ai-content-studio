import React, { useMemo } from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import type { ThreeEnvironmentSpec } from './types';

/**
 * AnimatedProps — gliding futuristic hover-train on the elevated monorail,
 * stylized glowing street lamps, floating data drones, and atmospheric 3D bokeh particles.
 */
export const AnimatedProps: React.FC<{
  spec?: ThreeEnvironmentSpec;
}> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const t = frame / fps;
  const progress = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));

  const showTrain = spec?.showHoverTrain ?? true;
  const showDrones = spec?.showDrones ?? true;
  const accents = spec?.accentColors ?? ['#55B8C8', '#FFB86C', '#8B7CFF', '#47C992'];
  const particleCount = Math.min(48, Math.max(12, spec?.particleCount ?? 32));

  // Hover-train smoothly gliding left-to-right across the elevated viaduct
  const trainX = interpolate(progress, [0, 1], [-12.5, 11.5]);

  const particles = useMemo(() => {
    return Array.from({ length: particleCount }).map((_, idx) => {
      const seed = idx + 1;
      return {
        x: (((seed * 47) % 100) / 100 - 0.5) * 11.5,
        y: 0.7 + (((seed * 29) % 100) / 100) * 6.5,
        z: 3.5 - (((seed * 61) % 100) / 100) * 16.5,
        size: 0.055 + (seed % 3) * 0.025,
        speed: 0.45 + (seed % 5) * 0.14,
        color: accents[seed % accents.length],
      };
    });
  }, [particleCount, accents]);

  const streetLamps = [-1.5, -5.5, -9.5];

  return (
    <group>
      {/* Elevated Futuristic Hover-Train */}
      {showTrain && (
        <group position={[trainX, 4.92, -7.8]}>
          {[-2.4, 0, 2.4].map((offsetX, carIdx) => (
            <group key={carIdx} position={[offsetX, 0, 0]}>
              <mesh>
                <boxGeometry args={[2.15, 0.64, 0.72]} />
                <meshStandardMaterial color="#E6EEF8" roughness={0.35} metalness={0.3} />
              </mesh>
              {/* Glowing cyan cabin window band */}
              <mesh position={[0, 0.08, 0.37]}>
                <boxGeometry args={[1.82, 0.22, 0.04]} />
                <meshBasicMaterial color={accents[0]} />
              </mesh>
              {/* Under-glow hover strip */}
              <mesh position={[0, -0.34, 0]}>
                <boxGeometry args={[1.95, 0.06, 0.5]} />
                <meshBasicMaterial color={accents[2 % accents.length]} />
              </mesh>
            </group>
          ))}
          {/* Headlight cone */}
          <mesh position={[4.1, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
            <coneGeometry args={[0.65, 2.2, 12, 1, true]} />
            <meshBasicMaterial color="#FFF3C4" transparent opacity={0.22} depthWrite={false} />
          </mesh>
        </group>
      )}

      {/* Futuristic Street Lamps flanking the walkway */}
      {streetLamps.map((z, idx) => (
        <group key={idx}>
          {[-2.25, 2.25].map((lx, side) => (
            <group key={side} position={[lx, 0, z]}>
              <mesh position={[0, 1.65, 0]}>
                <cylinderGeometry args={[0.045, 0.065, 3.3, 8]} />
                <meshStandardMaterial color="#344063" roughness={0.5} metalness={0.4} />
              </mesh>
              <mesh position={[lx < 0 ? 0.22 : -0.22, 3.25, 0]}>
                <sphereGeometry args={[0.16, 12, 12]} />
                <meshBasicMaterial color={side === 0 ? accents[0] : accents[1]} />
              </mesh>
            </group>
          ))}
        </group>
      ))}

      {/* Floating Holo-Drones / Data Crystals */}
      {showDrones &&
        [
          { bx: -1.8, by: 3.1, bz: -0.6, col: accents[0], phase: 0 },
          { bx: 2.0, by: 3.6, bz: -2.5, col: accents[1], phase: 2.1 },
          { bx: -1.3, by: 4.1, bz: -5.2, col: accents[2 % accents.length], phase: 4.2 },
        ].map((d, i) => (
          <group
            key={i}
            position={[
              d.bx + Math.sin(t * 1.2 + d.phase) * 0.28,
              d.by + Math.cos(t * 1.8 + d.phase) * 0.22,
              d.bz,
            ]}
            rotation={[t * 0.7, t * 1.1 + d.phase, 0]}
          >
            <mesh>
              <octahedronGeometry args={[0.24, 0]} />
              <meshStandardMaterial
                color={d.col}
                emissive={d.col}
                emissiveIntensity={0.65}
                roughness={0.25}
              />
            </mesh>
          </group>
        ))}

      {/* Atmospheric Environmental Particles (glowing dust / cyber fireflies) */}
      {particles.map((p, idx) => (
        <mesh
          key={idx}
          position={[
            p.x + Math.sin(t * p.speed + idx) * 0.35,
            p.y + Math.cos(t * p.speed * 0.8 + idx) * 0.28,
            p.z,
          ]}
        >
          <sphereGeometry args={[p.size, 6, 6]} />
          <meshBasicMaterial color={p.color} transparent opacity={0.72} />
        </mesh>
      ))}
    </group>
  );
};
