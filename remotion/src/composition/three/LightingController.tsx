import React from 'react';
import * as THREE from 'three';
import type { ThreeEnvironmentSpec } from './types';

/**
 * LightingController — atmospheric multi-point lighting, exponential depth fog,
 * and volumetric-looking light shafts tuned to run cleanly on Intel UHD Graphics 730.
 */
export const LightingController: React.FC<{
  spec?: ThreeEnvironmentSpec;
}> = ({ spec }) => {
  const atmosphere = spec?.atmosphere ?? 'NEON_HAZE';
  const fogColor = spec?.fogColor ?? (atmosphere === 'SUNSET_GLOW' ? '#462A59' : '#181E3C');
  const fogDensity = spec?.fogDensity ?? (atmosphere === 'CLEAR' ? 0.015 : 0.038);
  const showLightShafts = spec?.showLightShafts ?? true;
  const keyColor = atmosphere === 'SUNSET_GLOW' ? '#FFBE86' : '#C9E7FF';
  const rimColor = atmosphere === 'SUNSET_GLOW' ? '#8B7CFF' : '#55B8C8';

  return (
    <>
      <fogExp2 attach="fog" args={[fogColor, fogDensity]} />
      <hemisphereLight args={[keyColor, '#1D2240', 1.15]} />
      <directionalLight position={[6, 11, 7]} intensity={1.45} color={keyColor} />
      <directionalLight position={[-7, 6, -4]} intensity={0.85} color={rimColor} />
      <pointLight position={[0, 3.2, 2.2]} intensity={1.3} distance={12} color="#FFE4C4" />
      <pointLight position={[-3.2, 3.4, -4.2]} intensity={1.6} distance={14} color="#55B8C8" />
      <pointLight position={[3.2, 3.4, -4.2]} intensity={1.6} distance={14} color="#8B7CFF" />

      {/* Volumetric-looking painted light shafts (lightweight additive cones — zero heavy shader pass) */}
      {showLightShafts && (
        <group>
          <mesh position={[-1.4, 4.6, -5.5]} rotation={[0.12, 0, -0.24]}>
            <coneGeometry args={[2.1, 10.5, 16, 1, true]} />
            <meshBasicMaterial
              color={atmosphere === 'SUNSET_GLOW' ? '#FFD29D' : '#85D8FF'}
              transparent
              opacity={0.075}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
          <mesh position={[2.2, 5.1, -8.5]} rotation={[0.08, 0, 0.22]}>
            <coneGeometry args={[2.5, 11.5, 16, 1, true]} />
            <meshBasicMaterial
              color="#B8A9FF"
              transparent
              opacity={0.065}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
        </group>
      )}
    </>
  );
};
