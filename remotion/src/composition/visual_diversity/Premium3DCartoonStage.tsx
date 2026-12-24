import React from 'react';
import { ThreeCanvas } from '@remotion/three';
import { useFrame, useThree } from '@react-three/fiber';
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import * as THREE from 'three';
import { solveKineticFontSize } from '../flat_vector/KineticTypography';
import { LookDevLayer } from './LookDevLayer';
import type { LookDevSpec, Premium3DCartoonSceneSpec } from './types';

/**
 * Smooth 3D Studio Orbit + Dolly Camera Rig for Premium 3D Cartoon scenes.
 */
const CartoonStudioCamera: React.FC<{ cameraMotion?: string }> = ({ cameraMotion = 'ORBIT' }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { camera } = useThree();
  const p = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const ease = Easing.inOut(Easing.cubic)(p);

  useFrame(() => {
    if (cameraMotion === 'LOW_ANGLE') {
      camera.position.set(
        interpolate(ease, [0, 1], [-2.2, 2.0]),
        interpolate(ease, [0, 1], [1.1, 1.8]),
        interpolate(ease, [0, 1], [7.6, 6.2]),
      );
      camera.lookAt(0, 1.3, 0);
    } else if (cameraMotion === 'DOLLY_IN') {
      camera.position.set(
        interpolate(ease, [0, 1], [1.2, 0.2]),
        interpolate(ease, [0, 1], [2.4, 1.9]),
        interpolate(ease, [0, 1], [8.8, 5.6]),
      );
      camera.lookAt(0, 1.25, 0);
    } else {
      // Smooth Studio Orbit around the sculpted 3D cartoon world
      const angle = interpolate(ease, [0, 1], [-0.55, 0.58]);
      const radius = interpolate(ease, [0, 1], [7.8, 6.6]);
      camera.position.set(
        Math.sin(angle) * radius,
        interpolate(ease, [0, 1], [2.4, 2.0]),
        Math.cos(angle) * radius,
      );
      camera.lookAt(0, 1.2, 0);
    }
  });
  return null;
};

/**
 * Sculpted Soft-Shaded 3D Cartoon Hero (articulated head, glossy eyes, headphones, studio hoodie, waving arm).
 */
const SculptedCartoonHero: React.FC<{ primaryColor: string; secondaryColor: string }> = ({
  primaryColor,
  secondaryColor,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const bobY = Math.sin(t * 2.8) * 0.08;
  const headTiltZ = Math.sin(t * 1.9) * 0.09;
  const headTurnY = Math.sin(t * 1.4) * 0.22;
  const waveZ = 2.25 + Math.sin(t * 5.2) * 0.34;
  const leftArmZ = -0.35 + Math.sin(t * 2.2) * 0.14;
  const blinkScaleY = Math.abs(Math.sin(t * 0.85)) > 0.985 ? 0.12 : 1.0;

  return (
    <group position={[0, 0.2 + bobY, 0]}>
      {/* Rounded Studio Sneakers */}
      <mesh position={[-0.32, 0.16, 0.08]} castShadow>
        <capsuleGeometry args={[0.16, 0.18, 10, 16]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.35} />
      </mesh>
      <mesh position={[0.32, 0.16, 0.08]} castShadow>
        <capsuleGeometry args={[0.16, 0.18, 10, 16]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.35} />
      </mesh>

      {/* Legs */}
      <mesh position={[-0.3, 0.55, 0]} castShadow>
        <capsuleGeometry args={[0.15, 0.45, 10, 16]} />
        <meshStandardMaterial color="#1E293B" roughness={0.55} />
      </mesh>
      <mesh position={[0.3, 0.55, 0]} castShadow>
        <capsuleGeometry args={[0.15, 0.45, 10, 16]} />
        <meshStandardMaterial color="#1E293B" roughness={0.55} />
      </mesh>

      {/* Rounded Studio Hoodie Torso */}
      <mesh position={[0, 1.24, 0]} castShadow>
        <capsuleGeometry args={[0.52, 0.52, 16, 24]} />
        <meshStandardMaterial color={primaryColor} roughness={0.42} metalness={0.05} />
      </mesh>
      {/* Glowing Chest Emblem */}
      <mesh position={[0, 1.28, 0.49]}>
        <circleGeometry args={[0.16, 24]} />
        <meshStandardMaterial color={secondaryColor} emissive={secondaryColor} emissiveIntensity={0.9} />
      </mesh>

      {/* Left Arm (holding glowing creative orb) */}
      <group position={[-0.64, 1.46, 0]} rotation={[0.15, 0, leftArmZ]}>
        <mesh position={[0, -0.3, 0]} castShadow>
          <capsuleGeometry args={[0.14, 0.42, 10, 16]} />
          <meshStandardMaterial color={primaryColor} roughness={0.42} />
        </mesh>
        <mesh position={[0, -0.62, 0.08]}>
          <sphereGeometry args={[0.14, 16, 16]} />
          <meshStandardMaterial color="#FCD5B5" roughness={0.45} />
        </mesh>
        <mesh position={[0, -0.82, 0.24]}>
          <octahedronGeometry args={[0.2, 0]} />
          <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={0.85} roughness={0.2} />
        </mesh>
      </group>

      {/* Right Arm (friendly energetic studio wave!) */}
      <group position={[0.64, 1.48, 0]} rotation={[0.1, 0, waveZ]}>
        <mesh position={[0, -0.28, 0]} castShadow>
          <capsuleGeometry args={[0.14, 0.42, 10, 16]} />
          <meshStandardMaterial color={primaryColor} roughness={0.42} />
        </mesh>
        <mesh position={[0, -0.58, 0]}>
          <sphereGeometry args={[0.14, 16, 16]} />
          <meshStandardMaterial color="#FCD5B5" roughness={0.45} />
        </mesh>
      </group>

      {/* Expressive Sculpted 3D Cartoon Head */}
      <group position={[0, 2.24, 0]} rotation={[0, headTurnY, headTiltZ]}>
        <mesh castShadow>
          <sphereGeometry args={[0.62, 32, 32]} />
          <meshStandardMaterial color="#FCD5B5" roughness={0.38} />
        </mesh>
        {/* Stylized Sculpted Hair Cap + Front Tuft */}
        <mesh position={[0, 0.2, -0.06]}>
          <sphereGeometry args={[0.63, 24, 24, 0, Math.PI * 2, 0, Math.PI * 0.56]} />
          <meshStandardMaterial color="#1E1B4B" roughness={0.48} />
        </mesh>
        <mesh position={[0.16, 0.58, 0.32]} rotation={[0.4, 0.2, -0.3]}>
          <capsuleGeometry args={[0.16, 0.24, 10, 16]} />
          <meshStandardMaterial color="#1E1B4B" roughness={0.48} />
        </mesh>

        {/* Glossy Studio Headphones */}
        <mesh rotation={[0, 0, 0]}>
          <torusGeometry args={[0.66, 0.06, 12, 32, Math.PI]} />
          <meshStandardMaterial color={secondaryColor} roughness={0.22} metalness={0.35} />
        </mesh>
        <mesh position={[-0.66, 0.02, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.18, 0.18, 0.14, 20]} />
          <meshStandardMaterial color={secondaryColor} roughness={0.22} metalness={0.35} />
        </mesh>
        <mesh position={[0.66, 0.02, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.18, 0.18, 0.14, 20]} />
          <meshStandardMaterial color={secondaryColor} roughness={0.22} metalness={0.35} />
        </mesh>

        {/* Large Expressive 3D Cartoon Eyes with Specular Catchlights */}
        {[-0.21, 0.21].map((ex, idx) => (
          <group key={idx} position={[ex, 0.02, 0.54]} scale={[1, blinkScaleY, 1]}>
            <mesh>
              <sphereGeometry args={[0.11, 18, 18]} />
              <meshStandardMaterial color="#0F172A" roughness={0.1} metalness={0.2} />
            </mesh>
            <mesh position={[0.035, 0.04, 0.095]}>
              <sphereGeometry args={[0.035, 12, 12]} />
              <meshStandardMaterial color="#FFFFFF" emissive="#FFFFFF" emissiveIntensity={1.2} />
            </mesh>
          </group>
        ))}

        {/* Rosy Cheeks & Happy Smile */}
        <mesh position={[-0.32, -0.1, 0.48]}>
          <sphereGeometry args={[0.075, 14, 14]} />
          <meshStandardMaterial color="#FB7185" roughness={0.6} transparent opacity={0.65} />
        </mesh>
        <mesh position={[0.32, -0.1, 0.48]}>
          <sphereGeometry args={[0.075, 14, 14]} />
          <meshStandardMaterial color="#FB7185" roughness={0.6} transparent opacity={0.65} />
        </mesh>
        <mesh position={[0, -0.18, 0.56]} rotation={[0, 0, Math.PI]}>
          <torusGeometry args={[0.12, 0.026, 10, 20, Math.PI]} />
          <meshStandardMaterial color="#7C2D12" roughness={0.4} />
        </mesh>
      </group>
    </group>
  );
};

/**
 * Whimsical Floating 3D Studio Workshop Island + Orbiting Holographic Rings + Stylized Clouds.
 */
const WhimsicalCartoonWorld: React.FC<{ secondaryColor: string }> = ({ secondaryColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  return (
    <group>
      {/* Main Layered Floating Island Podium */}
      <mesh position={[0, -0.22, 0]} receiveShadow>
        <cylinderGeometry args={[2.35, 1.8, 0.55, 36]} />
        <meshStandardMaterial color="#312E81" roughness={0.45} />
      </mesh>
      <mesh position={[0, 0.08, 0]} receiveShadow>
        <cylinderGeometry args={[2.45, 2.35, 0.18, 36]} />
        <meshStandardMaterial color="#4F46E5" roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.18, 0]}>
        <torusGeometry args={[2.42, 0.05, 12, 48]} />
        <meshStandardMaterial color={secondaryColor} emissive={secondaryColor} emissiveIntensity={0.85} />
      </mesh>

      {/* Stylized 3D Pastel Trees on Island Rim */}
      {[
        [-1.7, 0.15, -0.8],
        [1.75, 0.15, -0.75],
      ].map(([x, y, z], idx) => (
        <group key={idx} position={[x, y, z]}>
          <mesh position={[0, 0.35, 0]}>
            <cylinderGeometry args={[0.09, 0.13, 0.7, 12]} />
            <meshStandardMaterial color="#92400E" roughness={0.7} />
          </mesh>
          <mesh position={[0, 0.95, 0]}>
            <sphereGeometry args={[0.42, 18, 18]} />
            <meshStandardMaterial color={idx === 0 ? '#34D399' : '#2DD4BF'} roughness={0.42} />
          </mesh>
          <mesh position={[0.18, 1.28, 0.08]}>
            <sphereGeometry args={[0.28, 16, 16]} />
            <meshStandardMaterial color="#6EE7B7" roughness={0.4} />
          </mesh>
        </group>
      ))}

      {/* Orbiting 3D Glowing Studio Rings & Creative Polyhedrons */}
      <group position={[0, 1.5, 0]} rotation={[0.28, t * 0.65, 0.16]}>
        <mesh>
          <torusGeometry args={[2.9, 0.035, 12, 64]} />
          <meshStandardMaterial color="#FDE047" emissive="#F59E0B" emissiveIntensity={0.7} />
        </mesh>
        {[0, 1, 2, 3, 4].map((i) => {
          const ang = (i / 5) * Math.PI * 2;
          return (
            <mesh key={i} position={[Math.cos(ang) * 2.9, Math.sin(t * 2 + i) * 0.25, Math.sin(ang) * 2.9]} rotation={[t, t * 1.2, 0]}>
              {i % 2 === 0 ? <dodecahedronGeometry args={[0.22, 0]} /> : <boxGeometry args={[0.3, 0.3, 0.3]} />}
              <meshStandardMaterial
                color={i % 2 === 0 ? '#38BDF8' : '#FB7185'}
                emissive={i % 2 === 0 ? '#0284C7' : '#E11D48'}
                emissiveIntensity={0.45}
                roughness={0.25}
              />
            </mesh>
          );
        })}
      </group>

      {/* Stylized Fluffy 3D Clouds Floating in Background */}
      {[
        [-3.2, 3.2, -3.5],
        [3.1, 2.7, -3.2],
        [0.4, 4.1, -4.4],
      ].map(([cx, cy, cz], idx) => (
        <group key={idx} position={[cx + Math.sin(t * 0.6 + idx) * 0.35, cy, cz]}>
          <mesh position={[0, 0, 0]}>
            <sphereGeometry args={[0.55, 18, 18]} />
            <meshStandardMaterial color="#E0E7FF" roughness={0.6} />
          </mesh>
          <mesh position={[-0.45, -0.1, 0]}>
            <sphereGeometry args={[0.38, 16, 16]} />
            <meshStandardMaterial color="#C7D2FE" roughness={0.6} />
          </mesh>
          <mesh position={[0.48, -0.08, 0]}>
            <sphereGeometry args={[0.42, 16, 16]} />
            <meshStandardMaterial color="#C7D2FE" roughness={0.6} />
          </mesh>
        </group>
      ))}
    </group>
  );
};

export const Premium3DCartoonStage: React.FC<{
  spec: Premium3DCartoonSceneSpec;
  lookDev?: LookDevSpec | null;
  fallbackTitle: string;
}> = ({ spec, lookDev, fallbackTitle }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const isPortrait = height > width;
  const titleSpring = spring({ frame: Math.max(0, frame - 5), fps, config: { damping: 14, stiffness: 150 } });

  const skyTop = spec.skyTop ?? '#1E1B4B';
  const skyBottom = spec.skyBottom ?? '#4338CA';
  const primaryColor = spec.primaryColor ?? '#F97316';
  const secondaryColor = spec.secondaryColor ?? '#38BDF8';
  const headline = spec.headline || fallbackTitle;
  const safeX = Math.round(width * 0.07);
  const headlineSize = solveKineticFontSize(headline, width - safeX * 2, height * (isPortrait ? 0.14 : 0.18), 2, 34, isPortrait ? 60 : 70);

  return (
    <LookDevLayer lookDev={lookDev} vectorCleanMode={false}>
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, ${skyTop} 0%, ${skyBottom} 100%)`,
          overflow: 'hidden',
        }}
      >
        <ThreeCanvas
          width={width}
          height={height}
          dpr={1}
          camera={{ fov: isPortrait ? 48 : 38, position: [0, 2.2, 7.6], near: 0.1, far: 80 }}
          gl={{
            antialias: true,
            alpha: true,
            powerPreference: 'default',
            preserveDrawingBuffer: true,
          }}
        >
          {/* 3-Point PBR Studio Lighting: Warm Key + Soft Sky Fill + Crisp Cyan Rim */}
          <hemisphereLight args={['#E0F2FE', '#312E81', 0.95]} />
          <directionalLight position={[5, 8, 6]} intensity={1.85} color="#FFF7ED" />
          <directionalLight position={[-6, 4, -5]} intensity={1.45} color="#38BDF8" />
          <pointLight position={[0, 3.2, 2.5]} intensity={1.1} color="#FDE047" distance={12} />
          <fog attach="fog" args={[new THREE.Color(skyBottom), 12, 28]} />

          <CartoonStudioCamera cameraMotion={spec.cameraMotion} />
          <WhimsicalCartoonWorld secondaryColor={secondaryColor} />
          <SculptedCartoonHero primaryColor={primaryColor} secondaryColor={secondaryColor} />
        </ThreeCanvas>

        {/* Clean Studio Glass Title Card in Top Safe Area */}
        <div
          style={{
            position: 'absolute',
            left: safeX,
            top: Math.round(height * (isPortrait ? 0.08 : 0.06)),
            width: width - safeX * 2,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            textAlign: 'center',
            gap: 10,
            opacity: titleSpring,
            transform: `translateY(${interpolate(titleSpring, [0, 1], [24, 0]).toFixed(1)}px)`,
            zIndex: 50,
            pointerEvents: 'none',
          }}
        >
          {spec.badgeText && (
            <div
              style={{
                padding: '7px 18px',
                borderRadius: 999,
                backgroundColor: 'rgba(15, 23, 42, 0.72)',
                border: `2px solid ${secondaryColor}`,
                color: '#E0F2FE',
                fontSize: isPortrait ? 19 : 21,
                fontWeight: 800,
                letterSpacing: '0.07em',
              }}
            >
              {spec.badgeText}
            </div>
          )}
          <div
            style={{
              fontSize: headlineSize,
              lineHeight: 1.18,
              fontWeight: 800,
              color: '#FFFFFF',
              textShadow: '0 6px 24px rgba(15, 23, 42, 0.75)',
            }}
          >
            {headline}
          </div>
          {spec.subheadline && (
            <div
              style={{
                fontSize: isPortrait ? 24 : 26,
                fontWeight: 600,
                color: '#BAE6FD',
                textShadow: '0 4px 14px rgba(15, 23, 42, 0.75)',
              }}
            >
              {spec.subheadline}
            </div>
          )}
        </div>
      </AbsoluteFill>
    </LookDevLayer>
  );
};
