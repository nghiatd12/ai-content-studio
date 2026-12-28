import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import type { FlatColorPalette, FlatTransitionKind } from './types';
import { computeGraphicTransitionState } from './flatVectorMath';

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
  const st = computeGraphicTransitionState(kind, frame, durationInFrames, width, height);

  let contentTransform = 'none';
  let overlay: React.ReactNode = null;

  if (kind === 'HORIZONTAL_WIPE' && st.overlayActive) {
    overlay = (
      <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
        <div
          style={{
            position: 'absolute',
            top: 0,
            bottom: 0,
            left: st.overlayOffsetPx,
            width,
            backgroundColor: palette.accent,
            borderLeft: `12px solid ${palette.outline}`,
          }}
        />
      </AbsoluteFill>
    );
  } else if (kind === 'VERTICAL_WIPE' && st.overlayActive) {
    overlay = (
      <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: st.overlayOffsetPx,
            height,
            backgroundColor: palette.bgSecondary,
            borderTop: `12px solid ${palette.accent}`,
          }}
        />
      </AbsoluteFill>
    );
  } else if (kind === 'OBJECT_SWEEP' && st.overlayActive) {
    overlay = (
      <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
        <div
          style={{
            position: 'absolute',
            top: -40,
            bottom: -40,
            left: st.overlayOffsetPx,
            width: Math.round(width * 0.4),
            transform: 'skewX(-10deg)',
            backgroundColor: palette.accent,
            borderLeft: `14px solid ${palette.outline}`,
            borderRight: `14px solid ${palette.outline}`,
          }}
        />
      </AbsoluteFill>
    );
  } else if ((kind === 'SHAPE_CIRCLE_EXPAND' || kind === 'MASK_REVEAL') && st.overlayActive) {
    overlay = (
      <AbsoluteFill style={{ pointerEvents: 'none', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
        <div
          style={{
            width: Math.max(width, height),
            height: Math.max(width, height),
            borderRadius: '50%',
            backgroundColor: palette.accent,
            border: `10px solid ${palette.outline}`,
            transform: `scale(${st.overlayScale.toFixed(4)})`,
          }}
        />
      </AbsoluteFill>
    );
  } else if (kind === 'TYPOGRAPHY_ZOOM') {
    contentTransform = `scale(${st.contentScale.toFixed(4)})`;
  } else if (kind === 'MATCH_MOVEMENT') {
    contentTransform = `scale(${st.contentScale.toFixed(4)}) translateX(${st.contentTranslateX.toFixed(1)}px)`;
  } else if (kind === 'COLOR_TRANSFORM' && st.overlayActive) {
    overlay = (
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          backgroundColor: palette.accent,
          opacity: st.overlayOpacity,
        }}
      />
    );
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
