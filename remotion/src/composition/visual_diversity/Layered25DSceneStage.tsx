import React from 'react';
import { AbsoluteFill, Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { solveKineticFontSize } from '../flat_vector/KineticTypography';
import { LookDevLayer } from './LookDevLayer';
import type { Layered25DSceneSpec, LookDevSpec } from './types';

/**
 * M10.4 Scene B Engine — Genuine Multi-Plane 2.5D Cinematic Illustration Stage.
 * Renders 6 independent parallax layers (Painted Sky + Sunbeams, Distant Mountain Ridge,
 * Illuminated Twilight Spires & Arched Skybridge, Volumetric Atmospheric Mist,
 * Rim-Lit Hero Traveler + Floating Golden Lanterns, Foreground Framing Foliage)
 * with depth-aware camera movement & selective Look-Dev — NOT scaling a single flat image!
 */
export const Layered25DSceneStage: React.FC<{
  spec: Layered25DSceneSpec;
  lookDev?: LookDevSpec | null;
  fallbackTitle: string;
}> = ({ spec, lookDev, fallbackTitle }) => {
  const frame = useCurrentFrame();
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const isPortrait = height > width;
  const t = frame / fps;
  const p = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const ease = Easing.inOut(Easing.cubic)(p);

  const skyTop = spec.skyTop ?? '#0D1533';
  const skyMid = spec.skyMid ?? '#37447A';
  const skyHorizon = spec.skyHorizon ?? '#F59E42';
  const rim = spec.rimLightColor ?? '#FDE68A';
  const dofPx = Math.round((lookDev?.depth_of_field ?? 0.25) * 7);

  // Independent depth-aware parallax shifts (far moves slowly, foreground moves dramatically)
  const camDolly = interpolate(ease, [0, 1], [1.0, 1.09]);
  const panBase = interpolate(ease, [0, 1], [-width * 0.045, width * 0.045]);
  const farShiftX = panBase * 0.25;
  const midShiftX = panBase * 0.65;
  const heroShiftX = panBase * 1.0;
  const fgShiftX = panBase * 1.65;

  // Smooth fade-in without black borders
  const titleSpring = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 130 } });
  const headline = spec.headline || fallbackTitle;
  const safeX = Math.round(width * 0.075);
  const titleBoxW = width - safeX * 2;
  const headlineSize = solveKineticFontSize(headline, titleBoxW, height * (isPortrait ? 0.16 : 0.2), 2, 36, isPortrait ? 64 : 74);

  const horizonY = Math.round(height * (isPortrait ? 0.56 : 0.6));
  const orbX = Math.round(width * 0.54 + farShiftX * 0.4);
  const orbY = Math.round(height * (isPortrait ? 0.42 : 0.45));

  return (
    <LookDevLayer lookDev={lookDev} vectorCleanMode={false}>
      <AbsoluteFill style={{ backgroundColor: skyTop, overflow: 'hidden' }}>
        {/* LAYER 1: Multi-Stop Painted Twilight Sky + Volumetric Sun Glow */}
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, ${skyTop} 0%, ${skyMid} 46%, ${skyHorizon} 86%, #FF7B54 100%)`,
          }}
        />

        {/* Optional subtle texture blend from approved Keyframe Candidate */}
        {spec.approvedKeyframeUrl && (
          <AbsoluteFill style={{ opacity: 0.22, mixBlendMode: 'soft-light' }}>
            <Img
              src={spec.approvedKeyframeUrl}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                transform: `scale(${(1.06 + ease * 0.06).toFixed(3)}) translateX(${(farShiftX * 0.4).toFixed(1)}px)`,
              }}
            />
          </AbsoluteFill>
        )}

        {/* Glowing Horizon Sun + Volumetric Light Shafts */}
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
          <defs>
            <radialGradient id="sunGlow25d" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#FFFBEB" stopOpacity="0.95" />
              <stop offset="35%" stopColor={rim} stopOpacity="0.65" />
              <stop offset="100%" stopColor={skyHorizon} stopOpacity="0" />
            </radialGradient>
            <linearGradient id="rayGrad25d" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={rim} stopOpacity="0.28" />
              <stop offset="100%" stopColor={rim} stopOpacity="0" />
            </linearGradient>
          </defs>
          <circle cx={orbX} cy={orbY} r={Math.min(width, height) * 0.34} fill="url(#sunGlow25d)" />
          <circle cx={orbX} cy={orbY} r={Math.min(width, height) * 0.11} fill="#FFFBEB" opacity="0.92" />
          {/* Diagonal cinematic light shafts */}
          {[-2, -1, 0, 1, 2].map((ri) => (
            <polygon
              key={ri}
              points={`${orbX + ri * 40},${orbY - 40} ${orbX + ri * 40 + 70},${orbY - 40} ${orbX + ri * 180 + 220},${height} ${orbX + ri * 180 - 110},${height}`}
              fill="url(#rayGrad25d)"
              opacity={0.45 + Math.sin(t * 1.4 + ri) * 0.12}
            />
          ))}
        </svg>

        {/* LAYER 2: Distant Mountain Ridge (Parallax 0.25x, gently softened) */}
        <AbsoluteFill
          style={{
            transform: `translateX(${farShiftX.toFixed(1)}px) scale(${(1.06 + (camDolly - 1) * 0.35).toFixed(4)})`,
            filter: dofPx > 1 ? `blur(${Math.max(1, Math.round(dofPx * 0.45))}px)` : undefined,
          }}
        >
          <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
            <path
              d={`M -80 ${height} L -80 ${horizonY - 30} Q ${width * 0.18} ${horizonY - 140} ${width * 0.38} ${horizonY - 60} Q ${width * 0.62} ${horizonY - 175} ${width * 0.85} ${horizonY - 70} L ${width + 80} ${horizonY - 110} L ${width + 80} ${height} Z`}
              fill="#1E2B56"
              opacity="0.82"
            />
            <path
              d={`M -80 ${height} L -80 ${horizonY + 15} Q ${width * 0.26} ${horizonY - 90} ${width * 0.52} ${horizonY - 10} Q ${width * 0.78} ${horizonY - 95} ${width + 80} ${horizonY + 10} L ${width + 80} ${height} Z`}
              fill="#152042"
              opacity="0.92"
            />
          </svg>
        </AbsoluteFill>

        {/* LAYER 3: Midground Illuminated Twilight Spires & Curved Skybridge (Parallax 0.65x) */}
        <AbsoluteFill
          style={{
            transform: `translateX(${midShiftX.toFixed(1)}px) scale(${(1.04 + (camDolly - 1) * 0.72).toFixed(4)})`,
          }}
        >
          <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
            {/* Glowing distant skyline spires with golden rim highlight edges */}
            {[
              { x: 0.06, w: 0.11, h: 0.26 },
              { x: 0.19, w: 0.13, h: 0.34 },
              { x: 0.36, w: 0.1, h: 0.23 },
              { x: 0.66, w: 0.12, h: 0.36 },
              { x: 0.81, w: 0.14, h: 0.29 },
            ].map((b, idx) => {
              const bx = Math.round(width * b.x);
              const bw = Math.round(width * b.w);
              const bh = Math.round(height * b.h);
              const by = Math.round(height * 0.76) - bh;
              return (
                <g key={idx}>
                  <rect x={bx} y={by} width={bw} height={bh + 120} rx={8} fill="#141C3A" />
                  {/* Golden sunset rim stroke on sun-facing edge */}
                  <rect x={idx < 3 ? bx + bw - 4 : bx} y={by} width={4} height={bh} fill={rim} opacity="0.65" />
                  {/* Warm glowing architectural windows */}
                  {Array.from({ length: 6 }).map((_, wi) => (
                    <rect
                      key={wi}
                      x={bx + Math.round(bw * 0.18)}
                      y={by + 24 + wi * 32}
                      width={Math.round(bw * 0.64)}
                      height={10}
                      rx={3}
                      fill={wi % 2 === 0 ? '#FCD34D' : '#38BDF8'}
                      opacity={0.78}
                    />
                  ))}
                </g>
              );
            })}

            {/* Arched Illuminated Skybridge */}
            <path
              d={`M -60 ${height * 0.74} Q ${width * 0.5} ${height * 0.65} ${width + 60} ${height * 0.72} L ${width + 60} ${height * 0.79} Q ${width * 0.5} ${height * 0.72} -60 ${height * 0.81} Z`}
              fill="#0E152E"
            />
            <path
              d={`M -60 ${height * 0.74} Q ${width * 0.5} ${height * 0.65} ${width + 60} ${height * 0.72}`}
              fill="none"
              stroke={rim}
              strokeWidth={4}
              opacity="0.85"
            />
          </svg>
        </AbsoluteFill>

        {/* LAYER 4: Drifting Atmospheric Mist Band (Independent velocity) */}
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            transform: `translateX(${(Math.sin(t * 0.5) * 44).toFixed(1)}px)`,
          }}
        >
          <div
            style={{
              position: 'absolute',
              left: '-15%',
              right: '-15%',
              top: isPortrait ? '56%' : '58%',
              height: isPortrait ? '22%' : '26%',
              background: `radial-gradient(ellipse at center, rgba(254, 215, 170, 0.34) 0%, rgba(251, 146, 60, 0.12) 48%, transparent 76%)`,
              filter: 'blur(26px)',
            }}
          />
        </AbsoluteFill>

        {/* LAYER 5: Hero Rim-Lit Illustrated Character + Rising Floating Lanterns (Parallax 1.0x) */}
        <AbsoluteFill
          style={{
            transform: `translateX(${heroShiftX.toFixed(1)}px) scale(${camDolly.toFixed(4)})`,
          }}
        >
          <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
            {/* Floating Golden Lanterns drifting upward independently */}
            {Array.from({ length: 14 }).map((_, li) => {
              const seedX = ((li * 197 + 83) % 100) / 100;
              const baseY = ((li * 131 + 41) % 68) / 100 + 0.14;
              const lx = width * (0.08 + seedX * 0.84) + Math.sin(t * 1.1 + li) * 18;
              const ly = height * baseY - ((t * (18 + (li % 4) * 7)) % (height * 0.38));
              const lr = 7 + (li % 3) * 4;
              return (
                <g key={li}>
                  <circle cx={lx} cy={ly} r={lr * 3.1} fill={rim} opacity={0.18 + Math.sin(t * 3 + li) * 0.06} />
                  <rect x={lx - lr * 0.75} y={ly - lr} width={lr * 1.5} height={lr * 2} rx={lr * 0.5} fill="#FEF3C7" stroke="#F59E0B" strokeWidth={2} />
                </g>
              );
            })}

            {/* Hero 2.5D Illustrated Overlook Balcony & Rim-Lit Traveler (Right Third Diagonal Composition) */}
            {(() => {
              const hx = Math.round(width * (isPortrait ? 0.64 : 0.72));
              const hy = Math.round(height * (isPortrait ? 0.8 : 0.84));
              const sc = isPortrait ? 1.08 : 1.15;
              const scarfWave = Math.sin(t * 3.2) * 16;
              return (
                <g transform={`translate(${hx}, ${hy}) scale(${sc})`}>
                  {/* Foreground diagonal stone/glass balcony railing */}
                  <polygon points="-580,20 340,-40 380,320 -580,320" fill="#0B1124" />
                  <line x1="-580" y1="20" x2="340" y2="-40" stroke={rim} strokeWidth="5" opacity="0.7" />

                  {/* Flowing crimson/amber scarf animated by twilight breeze */}
                  <path
                    d={`M -16 -188 Q ${-78} ${-198 + scarfWave} ${-148} ${-168 + scarfWave * 1.4} Q ${-95} ${-144 + scarfWave * 0.7} -14 -168 Z`}
                    fill="#FF7B54"
                    stroke={rim}
                    strokeWidth="2.5"
                  />

                  {/* Stylized Illustrated Coat Silhouette with Warm Golden Rim Highlight */}
                  <path
                    d="M -38 -176 L 34 -176 L 56 -10 L -52 -10 Z"
                    fill="#162142"
                    stroke={rim}
                    strokeWidth="3.5"
                  />
                  {/* Character Head facing twilight horizon */}
                  <circle cx="-2" cy="-212" r="34" fill="#1B264B" stroke={rim} strokeWidth="3.5" />
                  {/* Warm glowing holographic tablet / sketchbook held in hand */}
                  <rect x="-86" y="-142" width="54" height="36" rx="6" fill="#38BDF8" opacity="0.88" transform="rotate(-12 -60 -124)" />
                  <circle cx="-60" cy="-124" r="44" fill="#38BDF8" opacity="0.22" />
                </g>
              );
            })()}
          </svg>
        </AbsoluteFill>

        {/* LAYER 6: Foreground Framing Silhouette Foliage (Parallax 1.65x + Shallow DoF Blur) */}
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            transform: `translateX(${fgShiftX.toFixed(1)}px)`,
            filter: dofPx > 0 ? `blur(${Math.max(2, dofPx)}px)` : undefined,
          }}
        >
          <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
            <path
              d={`M -40 ${height} Q ${width * 0.14} ${height * 0.78} ${width * 0.28} ${height} Z`}
              fill="#070B18"
            />
            <path
              d={`M ${width * 0.76} ${height} Q ${width * 0.92} ${height * 0.76} ${width + 40} ${height} Z`}
              fill="#070B18"
            />
          </svg>
        </AbsoluteFill>

        {/* Viewer-Facing Editorial Vietnamese Title Card (Top Safe Zone — Never Overlapping Character) */}
        <div
          style={{
            position: 'absolute',
            left: safeX,
            top: Math.round(height * (isPortrait ? 0.085 : 0.07)),
            width: titleBoxW,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-start',
            gap: 12,
            opacity: titleSpring,
            transform: `translateY(${interpolate(titleSpring, [0, 1], [28, 0]).toFixed(1)}px)`,
            zIndex: 50,
          }}
        >
          {spec.badgeText && (
            <div
              style={{
                padding: '7px 18px',
                borderRadius: 999,
                backgroundColor: 'rgba(13, 21, 51, 0.76)',
                border: `2px solid ${rim}`,
                color: rim,
                fontSize: isPortrait ? 20 : 22,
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
              color: '#FFFBEB',
              textShadow: '0 6px 26px rgba(6, 10, 24, 0.82)',
              maxWidth: isPortrait ? '100%' : '76%',
            }}
          >
            {headline}
          </div>
          {spec.subheadline && (
            <div
              style={{
                fontSize: isPortrait ? 26 : 28,
                fontWeight: 600,
                color: '#FDE68A',
                textShadow: '0 4px 16px rgba(6, 10, 24, 0.8)',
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
