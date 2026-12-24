import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import type { FlatColorPalette, FlatTransitionKind } from './types';

/**
 * Full-bleed flat graphic transition wrapper (8 transitions, ZERO unexpected black borders).
 * Supports: OBJECT_SWEEP, HORIZONTAL_WIPE, VERTICAL_WIPE, SHAPE_CIRCLE_EXPAND,
 * MASK_REVEAL, TYPOGRAPHY_ZOOM, MATCH_MOVEMENT, COLOR_TRANSFORM.
 */
export const GraphicTransition: React.FC<{
  kind?: FlatTransitionKind;
  palette: FlatColorPalette;
  children: React.ReactNode;
}> = ({ kind = 'COLOR_TRANSFORM', palette, children }) => {
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();
  const inFrames = Math.min(14, Math.floor(durationInFrames / 4));
  const rawP = inFrames > 0 ? interpolate(frame, [0, inFrames], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }) : 1;
  const eased = Easing.out(Easing.cubic)(rawP);

  let contentTransform = 'none';
  let overlay: React.ReactNode = null;

  if (kind === 'HORIZONTAL_WIPE') {
    const bandX = interpolate(eased, [0, 1], [0, width * 1.05]);
    if (rawP < 0.98) {
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
          <div
            style={{
              position: 'absolute',
              top: 0,
              bottom: 0,
              left: bandX,
              width: width,
              backgroundColor: palette.accent,
              borderLeft: `12px solid ${palette.outline}`,
            }}
          />
        </AbsoluteFill>
      );
    }
  } else if (kind === 'VERTICAL_WIPE') {
    const bandY = interpolate(eased, [0, 1], [0, height * 1.05]);
    if (rawP < 0.98) {
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: bandY,
              height: height,
              backgroundColor: palette.bgSecondary,
              borderTop: `12px solid ${palette.accent}`,
            }}
          />
        </AbsoluteFill>
      );
    }
  } else if (kind === 'OBJECT_SWEEP') {
    const sweepX = interpolate(eased, [0, 1], [-width * 0.42, width * 1.2]);
    if (rawP < 0.98) {
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
          <div
            style={{
              position: 'absolute',
              top: -40,
              bottom: -40,
              left: sweepX,
              width: Math.round(width * 0.4),
              transform: 'skewX(-10deg)',
              backgroundColor: palette.accent,
              borderLeft: `14px solid ${palette.outline}`,
              borderRight: `14px solid ${palette.outline}`,
            }}
          />
        </AbsoluteFill>
      );
    }
  } else if (kind === 'SHAPE_CIRCLE_EXPAND' || kind === 'MASK_REVEAL') {
    const circleScale = interpolate(eased, [0, 1], [2.4, 0]);
    if (rawP < 0.98) {
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
          <div
            style={{
              width: Math.max(width, height),
              height: Math.max(width, height),
              borderRadius: '50%',
              backgroundColor: palette.accent,
              border: `10px solid ${palette.outline}`,
              transform: `scale(${circleScale.toFixed(4)})`,
            }}
          />
        </AbsoluteFill>
      );
    }
  } else if (kind === 'TYPOGRAPHY_ZOOM') {
    const sc = interpolate(eased, [0, 1], [1.14, 1]);
    contentTransform = `scale(${sc.toFixed(4)})`;
  } else if (kind === 'MATCH_MOVEMENT') {
    // Overscaled match pan so side edges NEVER show black borders
    const sc = interpolate(eased, [0, 1], [1.14, 1]);
    const tx = interpolate(eased, [0, 1], [-width * 0.05, 0]);
    contentTransform = `scale(${sc.toFixed(4)}) translateX(${tx.toFixed(1)}px)`;
  } else if (kind === 'COLOR_TRANSFORM') {
    const flashOpacity = interpolate(eased, [0, 0.5, 1], [0.42, 0.14, 0]);
    if (rawP < 0.98) {
      overlay = (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            backgroundColor: palette.accent,
            opacity: flashOpacity,
          }}
        />
      );
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bg, overflow: 'hidden' }}>
      <AbsoluteFill style={{ transform: contentTransform, transformOrigin: 'center center' }}>
        {children}
      </AbsoluteFill>
      {overlay}
    </AbsoluteFill>
  );
};
