import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import type { LookDevSpec } from './types';

/**
 * Selective 13-control Cinematic Look Development wrapper.
 * When vectorCleanMode=true (e.g. FLAT_VECTOR_2D), automatically disables bloom, grain, vignette & DoF
 * so flat vector shapes stay crisp without inappropriate photorealistic filters.
 */
export const LookDevLayer: React.FC<{
  lookDev?: LookDevSpec | null;
  vectorCleanMode?: boolean;
  children: React.ReactNode;
}> = ({ lookDev, vectorCleanMode = false, children }) => {
  const frame = useCurrentFrame();
  if (!lookDev) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  const exposure = lookDev.exposure ?? 0;
  const contrast = lookDev.contrast ?? 1;
  const saturation = lookDev.saturation ?? 1;
  const temperature = lookDev.temperature ?? 0;
  const tint = lookDev.tint ?? 0;
  const bloom = vectorCleanMode ? 0 : (lookDev.bloom ?? 0);
  const vignette = vectorCleanMode ? 0 : (lookDev.vignette ?? 0);
  const filmGrain = vectorCleanMode ? 0 : (lookDev.film_grain ?? 0);
  const highlights = lookDev.highlights ?? 0;
  const shadows = lookDev.shadows ?? 0;

  const brightness = Math.max(0.65, Math.min(1.4, 1 + exposure * 0.25 + highlights * 0.08 + shadows * 0.06));
  const sepiaAmt = temperature > 0 ? Math.min(0.28, temperature * 0.35) : 0;
  const hueDeg = Math.round(tint * 14 + (temperature < 0 ? temperature * 10 : 0));

  const filterStr = `brightness(${brightness.toFixed(3)}) contrast(${contrast.toFixed(3)}) saturate(${saturation.toFixed(3)}) sepia(${sepiaAmt.toFixed(3)}) hue-rotate(${hueDeg}deg)`;

  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <AbsoluteFill style={{ filter: filterStr }}>{children}</AbsoluteFill>

      {/* Selective soft warm/cool Bloom */}
      {bloom > 0.02 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            background:
              temperature >= 0
                ? `radial-gradient(circle at 50% 42%, rgba(255, 224, 150, ${(bloom * 0.24).toFixed(3)}), transparent 68%)`
                : `radial-gradient(circle at 50% 42%, rgba(125, 211, 252, ${(bloom * 0.22).toFixed(3)}), transparent 68%)`,
            mixBlendMode: 'screen',
          }}
        />
      )}

      {/* Selective Cinematic Vignette */}
      {vignette > 0.02 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            boxShadow: `inset 0 0 ${Math.round(90 + vignette * 140)}px rgba(6, 9, 20, ${(vignette * 0.85).toFixed(3)})`,
          }}
        />
      )}

      {/* Subtle Deterministic Film Grain */}
      {filmGrain > 0.02 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            opacity: Math.min(0.14, filmGrain * 0.32),
            backgroundImage: `radial-gradient(rgba(255,255,255,0.45) 1px, transparent 0)`,
            backgroundSize: '18px 18px',
            backgroundPosition: `${(frame * 7) % 18}px ${(frame * 11) % 18}px`,
          }}
        />
      )}
    </AbsoluteFill>
  );
};
