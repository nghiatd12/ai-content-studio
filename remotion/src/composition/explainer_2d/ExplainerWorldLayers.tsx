import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import {
  EXPLAINER_PALETTES,
  type CutawayConfigSpec,
  type ExplainerPalette,
  type ExplainerThemeKey,
} from './types';

export function resolveExplainerPalette(key?: ExplainerThemeKey): ExplainerPalette {
  if (key && EXPLAINER_PALETTES[key]) return EXPLAINER_PALETTES[key];
  return EXPLAINER_PALETTES.BIO_FILTRATION_GARDEN;
}

/**
 * 1. ExplainerCanvas — 1080×1920 vertical camera controller with smooth continuous horizontal pan
 * or cutaway zoom (always overscaled slightly when panning so ZERO black borders can ever appear).
 */
export const ExplainerCanvas: React.FC<{
  cameraMotion?: 'PAN_X' | 'ZOOM_CUTAWAY' | 'HOLD_STEADY' | 'REVEAL_WIDE';
  panStartPct?: number;
  panEndPct?: number;
  cutawayZoomScale?: number;
  skyTop: string;
  children: React.ReactNode;
}> = ({
  cameraMotion = 'PAN_X',
  panStartPct = -3,
  panEndPct = 3,
  cutawayZoomScale = 1.14,
  skyTop,
  children,
}) => {
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();
  const rawP = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const ease = Easing.inOut(Easing.cubic)(rawP);

  let scale = 1.0;
  let tx = 0;
  let ty = 0;

  if (cameraMotion === 'PAN_X') {
    const maxPan = Math.max(Math.abs(panStartPct), Math.abs(panEndPct), 3);
    scale = 1 + (maxPan * 2.4) / 100; // guarantee edges stay full-bleed!
    tx = (interpolate(ease, [0, 1], [panStartPct, panEndPct]) / 100) * width;
  } else if (cameraMotion === 'ZOOM_CUTAWAY') {
    const targetScale = Math.max(1.16, Math.min(1.26, cutawayZoomScale));
    scale = interpolate(ease, [0, 1], [1.0, targetScale]);
    // Keep vertical shift strictly within overscan margin ((scale - 1) * 0.42) so bottom edge NEVER exposes sky background
    ty = -height * ((scale - 1) * 0.42);
  } else if (cameraMotion === 'REVEAL_WIDE') {
    scale = interpolate(ease, [0, 1], [1.12, 1.0]);
  }

  return (
    <AbsoluteFill style={{ backgroundColor: skyTop, overflow: 'hidden' }}>
      <AbsoluteFill
        style={{
          transform: `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${scale.toFixed(4)})`,
          transformOrigin: 'center center',
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 2. LayeredEnvironment2D — Sky + animated sun/clouds + distant rolling hills + reusable surface structures
 * (greenhouse, control shed, solar roof, trees, fence, tank tower) with crisp cartoon dark outlines.
 */
export const LayeredEnvironment2D: React.FC<{
  palette: ExplainerPalette;
  horizonYPct?: number;
  structures?: Array<'GREENHOUSE' | 'CONTROL_SHED' | 'SOLAR_ROOF' | 'FENCE' | 'TREES' | 'TANK_TOWER'>;
}> = ({ palette, horizonYPct = 58, structures = ['TREES', 'FENCE', 'GREENHOUSE'] }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const horizonY = Math.round((horizonYPct / 100) * height);
  const grassTop = Math.round(horizonY - height * 0.1);
  const ol = palette.outline;

  const cloud1X = ((width * 0.22 + t * 18) % (width + 240)) - 120;
  const cloud2X = ((width * 0.68 + t * 12) % (width + 260)) - 130;
  const sunPulse = 1 + Math.sin(t * 1.8) * 0.03;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {/* Sky gradient */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 0,
          height: horizonY + 8,
          background: `linear-gradient(180deg, ${palette.skyTop} 0%, ${palette.skyBottom} 100%)`,
        }}
      />

      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        {/* Sun */}
        <g transform={`translate(${width * 0.85}, ${height * 0.085}) scale(${sunPulse.toFixed(3)})`}>
          <circle cx={0} cy={0} r={54} fill="#FFD94A" stroke={ol} strokeWidth={4} />
        </g>

        {/* Stylized cartoon clouds */}
        {[
          { x: cloud1X, y: height * 0.07, s: 1.0 },
          { x: cloud2X, y: height * 0.115, s: 0.84 },
        ].map((cl, i) => (
          <g key={i} transform={`translate(${cl.x.toFixed(1)}, ${cl.y.toFixed(1)}) scale(${cl.s})`}>
            <path
              d="M -62 18 Q -72 0 -46 -6 Q -34 -32 4 -24 Q 32 -30 46 -4 Q 72 0 60 18 Z"
              fill="#FFFFFF"
              stroke={ol}
              strokeWidth={3.5}
              strokeLinejoin="round"
            />
          </g>
        ))}

        {/* Rolling green distant hills */}
        <path
          d={`M -40 ${grassTop + 20} Q ${width * 0.24} ${grassTop - 115} ${width * 0.52} ${grassTop - 25} Q ${width * 0.78} ${grassTop - 125} ${width + 40} ${grassTop - 15} L ${width + 40} ${horizonY} L -40 ${horizonY} Z`}
          fill={palette.hillFar}
          stroke={ol}
          strokeWidth={3.5}
        />

        {/* Trees layer */}
        {structures.includes('TREES') &&
          [0.1, 0.24, 0.88].map((xp, idx) => {
            const tx = width * xp;
            const ty = grassTop + 14;
            const sway = Math.sin(t * 1.6 + idx) * 2.5;
            return (
              <g key={idx} transform={`translate(${tx}, ${ty}) rotate(${sway.toFixed(2)})`}>
                <rect x={-11} y={-76} width={22} height={82} rx={4} fill="#8D5B3E" stroke={ol} strokeWidth={3.5} />
                <circle cx={0} cy={-104} r={46} fill="#4FA84B" stroke={ol} strokeWidth={3.5} />
                <circle cx={-30} cy={-82} r={32} fill="#5EC258" stroke={ol} strokeWidth={3.5} />
                <circle cx={32} cy={-80} r={30} fill="#449940" stroke={ol} strokeWidth={3.5} />
              </g>
            );
          })}

        {/* Wooden / Eco Fence along midground */}
        {structures.includes('FENCE') && (
          <g>
            <rect x={0} y={grassTop - 20} width={width} height={10} fill="#B67B48" stroke={ol} strokeWidth={3} />
            <rect x={0} y={grassTop + 2} width={width} height={10} fill="#B67B48" stroke={ol} strokeWidth={3} />
            {Array.from({ length: 11 }).map((_, fi) => (
              <rect
                key={fi}
                x={fi * (width / 10) + 12}
                y={grassTop - 36}
                width={18}
                height={58}
                rx={3}
                fill="#9E6538"
                stroke={ol}
                strokeWidth={3}
              />
            ))}
          </g>
        )}

        {/* Surface Grass Strip */}
        <rect
          x={-20}
          y={grassTop + 16}
          width={width + 40}
          height={horizonY - grassTop - 16}
          fill={palette.grass}
          stroke={ol}
          strokeWidth={4}
        />

        {/* Eco Bio-Greenhouse / Filtration Facility on right side */}
        {structures.includes('GREENHOUSE') && (
          <g transform={`translate(${width * 0.75}, ${horizonY - 12})`}>
            <rect x={-135} y={-148} width={270} height={148} rx={10} fill="#E8F6FF" stroke={ol} strokeWidth={4} />
            {/* Glass ribs */}
            <line x1={-45} y1={-148} x2={-45} y2={0} stroke={ol} strokeWidth={3} />
            <line x1={45} y1={-148} x2={45} y2={0} stroke={ol} strokeWidth={3} />
            <line x1={-135} y1={-76} x2={135} y2={-76} stroke={ol} strokeWidth={3} />
            {/* Roof */}
            <polygon points="-155,-145 0,-218 155,-145" fill="#E46A44" stroke={ol} strokeWidth={4} strokeLinejoin="round" />
            {/* Door */}
            <rect x={-26} y={-86} width={52} height={86} rx={4} fill="#8C5A3C" stroke={ol} strokeWidth={3.5} />
            <circle cx={14} cy={-44} r={4.5} fill="#FFD43B" />
          </g>
        )}

        {/* Control Shed / Pump House on left side */}
        {structures.includes('CONTROL_SHED') && (
          <g transform={`translate(${width * 0.21}, ${horizonY - 10})`}>
            <rect x={-105} y={-124} width={210} height={124} rx={8} fill="#F5E6CC" stroke={ol} strokeWidth={4} />
            <polygon points="-122,-120 0,-184 122,-120" fill="#3B82F6" stroke={ol} strokeWidth={4} strokeLinejoin="round" />
            <rect x={-72} y={-88} width={56} height={46} rx={5} fill="#BAE6FD" stroke={ol} strokeWidth={3.5} />
            <rect x={14} y={-84} width={54} height={84} rx={4} fill="#475569" stroke={ol} strokeWidth={3.5} />
          </g>
        )}

        {/* Elevated Water Tank Tower */}
        {structures.includes('TANK_TOWER') && (
          <g transform={`translate(${width * 0.16}, ${horizonY - 12})`}>
            <line x1={-36} y1={0} x2={-24} y2={-130} stroke={ol} strokeWidth={6} />
            <line x1={36} y1={0} x2={24} y2={-130} stroke={ol} strokeWidth={6} />
            <line x1={-30} y1={-60} x2={30} y2={-60} stroke={ol} strokeWidth={4} />
            <rect x={-52} y={-205} width={104} height={82} rx={18} fill="#38BDF8" stroke={ol} strokeWidth={4} />
            <rect x={-44} y={-172} width={88} height={18} rx={6} fill="#E0F2FE" opacity={0.75} />
          </g>
        )}

        {/* Rooftop Solar Array */}
        {structures.includes('SOLAR_ROOF') && (
          <g transform={`translate(${width * 0.52}, ${horizonY - 12})`}>
            <rect x={-110} y={-108} width={220} height={108} rx={8} fill="#F8FAFC" stroke={ol} strokeWidth={4} />
            <polygon points="-126,-106 0,-176 126,-106" fill="#1E3A8A" stroke={ol} strokeWidth={4} strokeLinejoin="round" />
            <line x1={-62} y1={-140} x2={62} y2={-140} stroke="#60A5FA" strokeWidth={3} />
            <line x1={0} y1={-174} x2={0} y2={-106} stroke="#60A5FA" strokeWidth={3} />
          </g>
        )}
      </svg>
    </AbsoluteFill>
  );
};

/**
 * 3. CutawaySection — Underground & Underwater Cross-Section layer!
 * Renders soil strata, pebbles, growing underground root networks, cross-section water basins
 * with dynamic clarity/oxygenation state, animated rising bubbles, and buried conduit pipes with animated fluid flow.
 */
export const CutawaySection: React.FC<{
  palette: ExplainerPalette;
  config?: CutawayConfigSpec;
}> = ({ palette, config }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  if (config?.enabled === false) return null;

  const horizonY = Math.round(((config?.horizonYPct ?? 58) / 100) * height);
  const ol = palette.outline;
  const basins = config?.basins ?? [];
  const pipes = config?.pipes ?? [];
  const rootGrowth = config?.rootGrowth ?? 0.85;

  const waterFillForState = (state: string) => {
    if (state === 'TURBID') return { top: '#7C8A4B', bot: '#566134' };
    if (state === 'FILTERING') return { top: '#4EA8B8', bot: '#2F7D8E' };
    if (state === 'OXYGENATED') return { top: '#38CEF8', bot: '#1D8FCC' };
    return { top: '#38B6EE', bot: '#1E7CB8' };
  };

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        {/* Main Underground Soil Cross-Section */}
        <rect x={-20} y={horizonY} width={width + 40} height={height - horizonY + 40} fill={palette.soilBody} />
        {/* Topsoil dark crust band */}
        <rect x={-20} y={horizonY} width={width + 40} height={24} fill={palette.soilTop} stroke={ol} strokeWidth={4} />

        {/* Soil Strata Pebbles & Layers */}
        {config?.showSoilStrata !== false && (
          <g opacity={0.75}>
            {[
              [0.12, 0.7, 11], [0.28, 0.84, 9], [0.46, 0.91, 13], [0.68, 0.88, 10], [0.86, 0.78, 12],
              [0.19, 0.93, 8], [0.76, 0.95, 11], [0.35, 0.67, 7], [0.91, 0.9, 9],
            ].map(([xp, yp, r], idx) => (
              <circle
                key={idx}
                cx={width * xp}
                cy={height * yp}
                r={r}
                fill={idx % 2 === 0 ? '#A89483' : '#634838'}
                stroke={ol}
                strokeWidth={2.2}
              />
            ))}
          </g>
        )}

        {/* Growing Underground Plant Roots */}
        {config?.showRootSystems &&
          [0.15, 0.34].map((xp, ri) => {
            const rx = width * xp;
            const depth = 95 * rootGrowth;
            return (
              <g key={ri} stroke="#E8D7B9" strokeWidth={4} fill="none" strokeLinecap="round">
                <path d={`M ${rx} ${horizonY + 6} Q ${rx - 22} ${horizonY + depth * 0.5} ${rx - 44} ${horizonY + depth}`} />
                <path d={`M ${rx} ${horizonY + 6} Q ${rx + 8} ${horizonY + depth * 0.6} ${rx + 4} ${horizonY + depth * 1.1}`} />
                <path d={`M ${rx} ${horizonY + 6} Q ${rx + 28} ${horizonY + depth * 0.45} ${rx + 46} ${horizonY + depth * 0.92}`} />
              </g>
            );
          })}

        {/* Buried Conduit Pipes with Animated Flow Dashes */}
        {pipes.map((pipe, pi) => {
          if (!pipe.points || pipe.points.length < 2) return null;
          const d = pipe.points
            .map(([xp, yp], idx) => `${idx === 0 ? 'M' : 'L'} ${(xp / 100) * width} ${(yp / 100) * height}`)
            .join(' ');
          const sw = pipe.thickness ?? 26;
          return (
            <g key={pi}>
              {/* Outer dark casing */}
              <path d={d} fill="none" stroke={ol} strokeWidth={sw + 8} strokeLinecap="round" strokeLinejoin="round" />
              {/* Pipe body */}
              <path d={d} fill="none" stroke="#CBD5E1" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" />
              {/* Flowing liquid stream inside cutaway pipe */}
              <path
                d={d}
                fill="none"
                stroke={pipe.fluidColor ?? '#38BDF8'}
                strokeWidth={Math.max(8, sw - 10)}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={pipe.flowActive !== false ? '24 18' : undefined}
                strokeDashoffset={pipe.flowActive !== false ? -(frame * 3.2) : 0}
              />
            </g>
          );
        })}

        {/* Cutaway Water / Bio-Filter Basins */}
        {basins.map((b, bi) => {
          const bx = ((b.xPct - b.widthPct / 2) / 100) * width;
          const by = (b.yPct / 100) * height;
          const bw = (b.widthPct / 100) * width;
          const bh = (b.heightPct / 100) * height;
          const wf = waterFillForState(b.waterState);
          const waveY = Math.sin(t * 3.4 + bi) * 5;
          const bubbleCnt = Math.round((b.bubbleDensity ?? 0.5) * 14);
          const gradId = `basinGrad_${bi}`;

          return (
            <g key={bi}>
              <defs>
                <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={wf.top} />
                  <stop offset="100%" stopColor={wf.bot} />
                </linearGradient>
              </defs>
              {/* Cutaway basin bowl */}
              <path
                d={`M ${bx} ${by} Q ${bx} ${by + bh} ${bx + bw * 0.5} ${by + bh} Q ${bx + bw} ${by + bh} ${bx + bw} ${by} Z`}
                fill={`url(#${gradId})`}
                stroke={ol}
                strokeWidth={5}
              />
              {/* Animated surface wave highlight */}
              <path
                d={`M ${bx + 12} ${by + 12} Q ${bx + bw * 0.35} ${by + 12 + waveY} ${bx + bw * 0.65} ${by + 12 - waveY} T ${bx + bw - 12} ${by + 12}`}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={4}
                opacity={0.65}
              />
              {/* Stone rim pebbles along cutaway lip */}
              {Array.from({ length: 7 }).map((_, si) => (
                <ellipse
                  key={si}
                  cx={bx + (si / 6) * bw}
                  cy={by}
                  rx={16}
                  ry={10}
                  fill="#94A3B8"
                  stroke={ol}
                  strokeWidth={3}
                />
              ))}
              {/* Rising oxygen/filtration bubbles inside cutaway water */}
              {Array.from({ length: bubbleCnt }).map((_, bu) => {
                const seedX = ((bu * 73 + bi * 19 + 15) % 76) / 100 + 0.12;
                const rise = ((t * (42 + (bu % 4) * 14) + bu * 37) % Math.max(40, bh - 26));
                const cx = bx + bw * seedX + Math.sin(t * 3 + bu) * 6;
                const cy = by + bh - 16 - rise;
                const r = 5 + (bu % 3) * 3.5;
                return (
                  <circle
                    key={bu}
                    cx={cx}
                    cy={cy}
                    r={r}
                    fill="#E0F7FF"
                    stroke="#38BDF8"
                    strokeWidth={2}
                    opacity={0.9}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};
