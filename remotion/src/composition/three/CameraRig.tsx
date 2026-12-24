import React, { useEffect } from 'react';
import { useThree } from '@react-three/fiber';
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import type { ThreeCameraSpec } from './types';

/**
 * AnimatedCamera (Upgraded M10.1 Camera Direction Engine).
 * Supports all 11 cinematic shot types with eased camera paths, FOV control,
 * dual-point lookAt interpolation (startLookAt -> endLookAt), and smooth pitch/roll:
 * ESTABLISHING_WIDE, MEDIUM_SHOT, CLOSE_UP, EXTREME_CLOSE_UP, OVER_THE_SHOULDER,
 * TRACKING_SHOT, DOLLY_IN, DOLLY_OUT, ORBIT_SHOT, LOW_ANGLE, HIGH_ANGLE.
 */
export const AnimatedCamera: React.FC<{
  spec?: ThreeCameraSpec;
}> = ({ spec }) => {
  const { camera } = useThree();
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  const shot = spec?.shotType ?? spec?.movement ?? 'DOLLY_IN';
  const rawT = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const eased = Easing.inOut(Easing.cubic)(rawT);
  const sec = frame / fps;

  // Smart shot-type defaults when caller doesn't override exact coordinates
  let defaultStart: [number, number, number] = [0, 2.3, 9.2];
  let defaultEnd: [number, number, number] = [0, 2.0, 6.2];
  let defaultLookStart: [number, number, number] = [0, 1.5, 0];
  let defaultLookEnd: [number, number, number] = [0, 1.5, 0];
  let defaultFov = 44;

  switch (shot) {
    case 'ESTABLISHING_WIDE':
      defaultStart = [-1.8, 3.6, 11.4];
      defaultEnd = [0.6, 2.5, 8.2];
      defaultLookStart = [0, 2.1, -2.5];
      defaultLookEnd = [0, 1.5, 0.5];
      defaultFov = 52;
      break;
    case 'MEDIUM_SHOT':
      defaultStart = [-0.6, 1.9, 6.4];
      defaultEnd = [0.5, 1.85, 5.7];
      defaultLookStart = [0, 1.6, 0.8];
      defaultLookEnd = [0, 1.6, 0.8];
      defaultFov = 40;
      break;
    case 'CLOSE_UP':
      defaultStart = [0.25, 2.15, 4.7];
      defaultEnd = [-0.15, 2.1, 3.9];
      defaultLookStart = [0, 2.05, 1.2];
      defaultLookEnd = [0, 2.05, 1.2];
      defaultFov = 35;
      break;
    case 'EXTREME_CLOSE_UP':
      defaultStart = [0.1, 2.25, 3.6];
      defaultEnd = [0.0, 2.25, 3.15];
      defaultLookStart = [0, 2.2, 1.3];
      defaultLookEnd = [0, 2.2, 1.3];
      defaultFov = 30;
      break;
    case 'OVER_THE_SHOULDER':
      defaultStart = [-1.35, 2.15, 4.15];
      defaultEnd = [-0.85, 2.05, 3.55];
      defaultLookStart = [0.45, 1.95, -2.2];
      defaultLookEnd = [0.35, 1.9, -2.4];
      defaultFov = 46;
      break;
    case 'TRACKING_SHOT':
      defaultStart = [-3.0, 1.85, 6.4];
      defaultEnd = [2.2, 1.75, 5.8];
      defaultLookStart = [-1.2, 1.45, 0.6];
      defaultLookEnd = [0.9, 1.5, 0.6];
      defaultFov = 44;
      break;
    case 'DOLLY_OUT':
      defaultStart = [0, 2.0, 5.2];
      defaultEnd = [0.4, 3.2, 10.6];
      defaultLookStart = [0, 1.6, 0.5];
      defaultLookEnd = [0, 2.0, -1.5];
      defaultFov = 48;
      break;
    case 'LOW_ANGLE':
      defaultStart = [-0.7, 0.92, 5.8];
      defaultEnd = [0.45, 1.15, 4.8];
      defaultLookStart = [0, 2.25, 0.5];
      defaultLookEnd = [0, 2.35, 0.5];
      defaultFov = 48;
      break;
    case 'HIGH_ANGLE':
      defaultStart = [-1.2, 4.6, 7.6];
      defaultEnd = [1.4, 5.2, 9.8];
      defaultLookStart = [0, 1.25, 0.8];
      defaultLookEnd = [0, 1.4, -0.5];
      defaultFov = 48;
      break;
    case 'ORBIT_SHOT':
    case 'ORBIT':
      defaultStart = [-2.2, 2.05, 6.4];
      defaultEnd = [2.2, 2.05, 6.4];
      defaultLookStart = [0, 1.6, 0.8];
      defaultLookEnd = [0, 1.6, 0.8];
      defaultFov = 42;
      break;
    default:
      break;
  }

  const startPos = spec?.startPos ?? defaultStart;
  const endPos = spec?.endPos ?? defaultEnd;
  const lookStart = spec?.startLookAt ?? spec?.lookAt ?? defaultLookStart;
  const lookEnd = spec?.endLookAt ?? spec?.lookAt ?? defaultLookEnd;
  const fov = spec?.fov ?? defaultFov;
  const handheld = spec?.handheldStrength ?? 0.03;

  useEffect(() => {
    let cx = interpolate(eased, [0, 1], [startPos[0], endPos[0]]);
    let cy = interpolate(eased, [0, 1], [startPos[1], endPos[1]]);
    let cz = interpolate(eased, [0, 1], [startPos[2], endPos[2]]);

    if (shot === 'ORBIT_SHOT' || shot === 'ORBIT') {
      const lx = interpolate(eased, [0, 1], [lookStart[0], lookEnd[0]]);
      const lz = interpolate(eased, [0, 1], [lookStart[2], lookEnd[2]]);
      const radius = Math.hypot(startPos[0] - lx, startPos[2] - lz) || 6.4;
      const angle = interpolate(eased, [0, 1], [-0.42, 0.42]);
      cx = lx + Math.sin(angle) * radius;
      cz = lz + Math.cos(angle) * radius;
      cy = interpolate(eased, [0, 1], [startPos[1], endPos[1]]);
    } else if (shot === 'CRANE_UP') {
      cy = interpolate(eased, [0, 1], [startPos[1], startPos[1] + 2.5]);
    } else if (shot === 'PARALLAX_DRIFT') {
      cx = startPos[0] + Math.sin(eased * Math.PI) * 1.5;
      cz = interpolate(eased, [0, 1], [startPos[2], endPos[2]]);
    }

    const breathX = Math.sin(sec * 1.25) * handheld;
    const breathY = Math.cos(sec * 1.6) * handheld * 0.7;

    camera.position.set(cx + breathX, cy + breathY, cz);
    if ('fov' in camera && typeof camera.fov === 'number' && Math.abs(camera.fov - fov) > 0.1) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }

    const tx = interpolate(eased, [0, 1], [lookStart[0], lookEnd[0]]);
    const ty = interpolate(eased, [0, 1], [lookStart[1], lookEnd[1]]);
    const tz = interpolate(eased, [0, 1], [lookStart[2], lookEnd[2]]);
    camera.lookAt(tx, ty, tz);
  }, [camera, eased, sec, shot, fov, startPos, endPos, lookStart, lookEnd, handheld]);

  return null;
};

export const CameraRig: React.FC<{
  spec?: ThreeCameraSpec;
  children?: React.ReactNode;
}> = ({ spec, children }) => (
  <>
    <AnimatedCamera spec={spec} />
    {children}
  </>
);
