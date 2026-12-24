import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import type { MotionBackdropSpec, MotionThemeSpec, ParticleKind, TimeOfDay } from '../types';

interface SkyPalette {
  top: string;
  mid: string;
  horizon: string;
  orbColor: string;
  orbGlow: string;
  farBuilding: string;
  midBuilding: string;
  nearBuilding: string;
  windowLit: string;
  windowAlt: string;
  orbY: number;
}

function getSkyPalette(timeOfDay: TimeOfDay, theme: MotionThemeSpec): SkyPalette {
  switch (timeOfDay) {
    case 'DAWN':
      return {
        top: '#0D1330',
        mid: '#2C2A5A',
        horizon: '#E88565',
        orbColor: '#FFD199',
        orbGlow: 'rgba(255, 166, 102, 0.45)',
        farBuilding: '#1C1D3E',
        midBuilding: '#151833',
        nearBuilding: '#0E1226',
        windowLit: '#FFE4A3',
        windowAlt: '#6AD4E8',
        orbY: 42,
      };
    case 'DAY':
      return {
        top: '#0B2447',
        mid: '#194A7A',
        horizon: '#55B8C8',
        orbColor: '#FFF3C4',
        orbGlow: 'rgba(130, 224, 240, 0.35)',
        farBuilding: '#1A3458',
        midBuilding: '#132844',
        nearBuilding: '#0D1D33',
        windowLit: '#D9F5FF',
        windowAlt: '#8B7CFF',
        orbY: 24,
      };
    case 'SUNSET':
      return {
        top: '#140E2E',
        mid: '#5B2256',
        horizon: '#F27D52',
        orbColor: '#FFB36B',
        orbGlow: 'rgba(242, 125, 82, 0.5)',
        farBuilding: '#2A163D',
        midBuilding: '#1B112E',
        nearBuilding: '#100C20',
        windowLit: '#FFD08A',
        windowAlt: '#FF7EA8',
        orbY: 46,
      };
    case 'NIGHT':
      return {
        top: '#060914',
        mid: '#10182E',
        horizon: '#1E2D52',
        orbColor: '#DCE8FF',
        orbGlow: 'rgba(139, 124, 255, 0.28)',
        farBuilding: '#0F162B',
        midBuilding: '#0B1122',
        nearBuilding: '#070B17',
        windowLit: '#55B8C8',
        windowAlt: '#FFD68A',
        orbY: 22,
      };
    case 'NEON_NIGHT':
    default:
      return {
        top: '#070912',
        mid: '#13122D',
        horizon: '#281E52',
        orbColor: theme.accent_secondary || '#55B8C8',
        orbGlow: 'rgba(139, 124, 255, 0.42)',
        farBuilding: '#141530',
        midBuilding: '#0F1124',
        nearBuilding: '#090B17',
        windowLit: theme.accent_secondary || '#55B8C8',
        windowAlt: theme.accent_primary || '#8B7CFF',
        orbY: 26,
      };
  }
}

const FAR_BUILDINGS = [
  { x: 0, w: 95, h: 360 },
  { x: 85, w: 120, h: 480, spire: true },
  { x: 195, w: 85, h: 310 },
  { x: 270, w: 135, h: 520, dome: true },
  { x: 395, w: 100, h: 390 },
  { x: 485, w: 145, h: 560, spire: true },
  { x: 620, w: 95, h: 340 },
  { x: 705, w: 130, h: 490 },
  { x: 825, w: 110, h: 420 },
  { x: 925, w: 140, h: 540, spire: true },
  { x: 1055, w: 100, h: 360 },
  { x: 1145, w: 130, h: 470 },
  { x: 1265, w: 115, h: 410 },
  { x: 1370, w: 145, h: 510 },
];

const MID_BUILDINGS = [
  { x: -20, w: 130, h: 430, neon: '#55B8C8' },
  { x: 105, w: 110, h: 340, neon: null },
  { x: 210, w: 155, h: 500, neon: '#8B7CFF' },
  { x: 360, w: 115, h: 380, neon: null },
  { x: 470, w: 165, h: 460, neon: '#47C992' },
  { x: 630, w: 125, h: 350, neon: null },
  { x: 750, w: 150, h: 520, neon: '#55B8C8' },
  { x: 895, w: 130, h: 400, neon: '#8B7CFF' },
  { x: 1020, w: 160, h: 470, neon: null },
  { x: 1175, w: 140, h: 390, neon: '#55B8C8' },
  { x: 1310, w: 155, h: 490, neon: '#8B7CFF' },
];

function deterministicRand(seed: number): number {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
}

export const ParticlesLayer: React.FC<{
  kind: ParticleKind;
  theme: MotionThemeSpec;
}> = ({ kind, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  if (kind === 'NONE') return null;

  const t = frame / fps;

  if (kind === 'STARS') {
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          {Array.from({ length: 55 }).map((_, i) => {
            const cx = deterministicRand(i + 1) * width;
            const cy = deterministicRand(i + 101) * height * 0.62;
            const r = 1.2 + deterministicRand(i + 201) * 2.5;
            const twinkle = 0.35 + 0.65 * Math.abs(Math.sin(t * (1.2 + (i % 4) * 0.5) + i));
            return (
              <circle
                key={i}
                cx={cx}
                cy={cy}
                r={r}
                fill={i % 5 === 0 ? theme.accent_secondary : '#FFFFFF'}
                opacity={twinkle}
              />
            );
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  if (kind === 'BOKEH') {
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          {Array.from({ length: 24 }).map((_, i) => {
            const baseX = deterministicRand(i + 11) * width;
            const baseY = deterministicRand(i + 51) * height;
            const speedY = 16 + deterministicRand(i + 71) * 24;
            const y = ((baseY - t * speedY) % (height + 120) + height + 120) % (height + 120) - 60;
            const x = baseX + Math.sin(t * 0.8 + i) * 18;
            const radius = 10 + deterministicRand(i + 91) * 28;
            const fill =
              i % 3 === 0
                ? theme.accent_primary
                : i % 3 === 1
                  ? theme.accent_secondary
                  : '#FFD199';
            return (
              <circle
                key={i}
                cx={x}
                cy={y}
                r={radius}
                fill={fill}
                opacity={0.12 + 0.08 * Math.sin(t * 1.5 + i)}
              />
            );
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  if (kind === 'CODE_RAIN') {
    const glyphs = ['01', '{}', '=>', '/>', 'fn', '&&', '[]', '::'];
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          {Array.from({ length: 22 }).map((_, i) => {
            const x = (i + 0.5) * (width / 22);
            const speed = 70 + (i % 5) * 35;
            const y = ((deterministicRand(i + 19) * height + t * speed) % (height + 160)) - 80;
            const label = glyphs[i % glyphs.length];
            return (
              <g key={i} opacity={0.16}>
                <line
                  x1={x}
                  y1={y - 70}
                  x2={x}
                  y2={y}
                  stroke={i % 2 === 0 ? theme.accent_secondary : theme.accent_primary}
                  strokeWidth={2}
                />
                <text
                  x={x}
                  y={y + 18}
                  textAnchor="middle"
                  fill={i % 2 === 0 ? theme.accent_secondary : theme.accent_primary}
                  fontFamily="Source Code Pro, monospace"
                  fontSize={16}
                  fontWeight={600}
                >
                  {label}
                </text>
              </g>
            );
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  // RAIN_STREAKS
  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        {Array.from({ length: 42 }).map((_, i) => {
          const x = deterministicRand(i + 300) * width;
          const speed = 420 + (i % 4) * 140;
          const y = ((deterministicRand(i + 400) * height + t * speed) % (height + 120)) - 60;
          return (
            <line
              key={i}
              x1={x}
              y1={y}
              x2={x - 10}
              y2={y + 42}
              stroke="#A9D6FF"
              strokeWidth={1.6}
              opacity={0.22}
            />
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

export const SceneBackdrop: React.FC<{
  backdrop: MotionBackdropSpec;
  theme: MotionThemeSpec;
}> = ({ backdrop, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const speed = backdrop.parallax_speed ?? 1.0;

  if (backdrop.type === 'FOOTAGE_ONLY') {
    return (
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, ${theme.bg_primary} 0%, ${theme.bg_secondary} 100%)`,
        }}
      />
    );
  }

  const sky = getSkyPalette(backdrop.time_of_day, theme);

  if (backdrop.type === 'DEV_WORKSPACE') {
    const windowScroll = (t * 14 * speed) % 360;
    const steamShift = Math.sin(t * 2.4) * 8;
    const isPortrait = height > width;
    const deskY = isPortrait ? height * 0.70 : height * 0.66;
    const winTop = isPortrait ? height * 0.26 : height * 0.1;
    const winHeight = isPortrait ? height * 0.36 : height * 0.48;
    const winLeft = width * 0.08;
    const winW = width * 0.84;

    return (
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 35%, ${theme.bg_secondary} 0%, #090C15 100%)`,
        }}
      >
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          <defs>
            <linearGradient id="wsSky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={sky.top} />
              <stop offset="55%" stopColor={sky.mid} />
              <stop offset="100%" stopColor={sky.horizon} />
            </linearGradient>
            <linearGradient id="lampGlow" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={theme.accent_primary} stopOpacity="0.32" />
              <stop offset="100%" stopColor={theme.accent_primary} stopOpacity="0" />
            </linearGradient>
            <clipPath id="wsWindowClip">
              <rect x={winLeft} y={winTop} width={winW} height={winHeight} rx={24} />
            </clipPath>
          </defs>

          {/* Panoramic window with glowing city skyline outside */}
          <rect
            x={winLeft - 6}
            y={winTop - 6}
            width={winW + 12}
            height={winHeight + 12}
            rx={28}
            fill="#1D2436"
            stroke="#33405E"
            strokeWidth={3}
          />
          <g clipPath="url(#wsWindowClip)">
            <rect x={winLeft} y={winTop} width={winW} height={winHeight} fill="url(#wsSky)" />
            <circle
              cx={winLeft + winW * 0.78}
              cy={winTop + winHeight * 0.28}
              r={46}
              fill={sky.orbColor}
              opacity={0.9}
            />
            <g transform={`translate(${winLeft - windowScroll * 0.25}, ${winTop + winHeight})`}>
              {FAR_BUILDINGS.map((b, idx) => (
                <rect
                  key={idx}
                  x={b.x * 0.72}
                  y={-b.h * 0.45}
                  width={b.w * 0.72}
                  height={b.h * 0.45}
                  fill={sky.farBuilding}
                />
              ))}
              {MID_BUILDINGS.map((b, idx) => (
                <g key={`m-${idx}`}>
                  <rect
                    x={b.x * 0.76}
                    y={-b.h * 0.36}
                    width={b.w * 0.72}
                    height={b.h * 0.36}
                    fill={sky.midBuilding}
                  />
                  {b.neon && (
                    <rect
                      x={b.x * 0.76 + 10}
                      y={-b.h * 0.36 + 14}
                      width={b.w * 0.5}
                      height={4}
                      fill={b.neon}
                      opacity={0.85}
                    />
                  )}
                </g>
              ))}
            </g>
            {/* Window mullion dividers */}
            <line
              x1={winLeft + winW * 0.33}
              y1={winTop}
              x2={winLeft + winW * 0.33}
              y2={winTop + winHeight}
              stroke="#1B2235"
              strokeWidth={10}
            />
            <line
              x1={winLeft + winW * 0.67}
              y1={winTop}
              x2={winLeft + winW * 0.67}
              y2={winTop + winHeight}
              stroke="#1B2235"
              strokeWidth={10}
            />
          </g>

          {/* Warm ambient desk lamp cone */}
          <polygon
            points={`${width * 0.16},${deskY - 220} ${width * 0.04},${deskY + 120} ${width * 0.42},${deskY + 120}`}
            fill="url(#lampGlow)"
          />

          {/* Studio Desk Surface */}
          <rect x={0} y={deskY} width={width} height={height - deskY} fill="#141926" />
          <rect x={0} y={deskY} width={width} height={8} fill="#2A354F" />

          {/* Dual Glowing Code Monitors on Desk */}
          <g transform={`translate(${width * 0.5}, ${deskY - 14})`}>
            {/* Monitor Stand */}
            <rect x={-16} y={-55} width={32} height={58} rx={4} fill="#252F47" />
            <rect x={-75} y={-6} width={150} height={12} rx={6} fill="#313E5C" />
            {/* Main Ultrawide Monitor */}
            <rect
              x={-230}
              y={-210}
              width={460}
              height={165}
              rx={14}
              fill="#0D121F"
              stroke={theme.accent_secondary}
              strokeOpacity={0.55}
              strokeWidth={3}
            />
            {/* Animated syntax-highlighted code lines */}
            {Array.from({ length: 7 }).map((_, lineIdx) => {
              const barW = 70 + ((lineIdx * 57) % 190);
              const pulse = 0.65 + 0.35 * Math.sin(t * 3 + lineIdx);
              const barColor =
                lineIdx % 3 === 0
                  ? theme.accent_primary
                  : lineIdx % 3 === 1
                    ? theme.accent_secondary
                    : '#47C992';
              return (
                <g key={lineIdx}>
                  <rect
                    x={-200}
                    y={-184 + lineIdx * 19}
                    width={32}
                    height={8}
                    rx={4}
                    fill="#34405A"
                  />
                  <rect
                    x={-156 + (lineIdx % 2) * 18}
                    y={-184 + lineIdx * 19}
                    width={barW}
                    height={8}
                    rx={4}
                    fill={barColor}
                    opacity={pulse}
                  />
                </g>
              );
            })}
            {/* Steaming Coffee Mug on Right Side of Desk */}
            <g transform="translate(275, -42)">
              <path
                d={`M 12 -10 Q ${12 + steamShift} -30 16 -48`}
                stroke="#E5ECF8"
                strokeWidth={3}
                strokeLinecap="round"
                fill="none"
                opacity={0.45}
              />
              <path
                d={`M 26 -10 Q ${26 - steamShift} -32 28 -52`}
                stroke="#E5ECF8"
                strokeWidth={2.5}
                strokeLinecap="round"
                fill="none"
                opacity={0.35}
              />
              <rect x={0} y={0} width={40} height={42} rx={7} fill="#E2E8F0" />
              <path
                d="M 40 10 C 56 10 56 32 40 32"
                stroke="#CBD5E1"
                strokeWidth={5}
                fill="none"
              />
              <rect x={6} y={14} width={28} height={12} rx={3} fill={theme.accent_primary} />
            </g>
          </g>
        </svg>
        <ParticlesLayer kind={backdrop.particles ?? 'BOKEH'} theme={theme} />
      </AbsoluteFill>
    );
  }

  if (backdrop.type === 'DATA_GRID' || backdrop.type === 'COSMOS_GRADIENT') {
    const gridOffset = (t * 48 * speed) % 80;
    const horizonY = height * 0.56;
    return (
      <AbsoluteFill
        style={{
          background:
            backdrop.type === 'COSMOS_GRADIENT'
              ? `radial-gradient(circle at 50% 35%, #23184A 0%, #0B1021 62%, #05070F 100%)`
              : `linear-gradient(180deg, ${theme.bg_primary} 0%, ${theme.bg_secondary} 60%, #090C18 100%)`,
        }}
      >
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          {/* Glowing geometric rings */}
          <circle
            cx={width * 0.5}
            cy={height * 0.42}
            r={Math.min(width, height) * 0.28 + Math.sin(t * 1.4) * 10}
            fill="none"
            stroke={theme.accent_primary}
            strokeWidth={2.5}
            opacity={0.28}
          />
          <circle
            cx={width * 0.5}
            cy={height * 0.42}
            r={Math.min(width, height) * 0.36}
            fill="none"
            stroke={theme.accent_secondary}
            strokeWidth={1.5}
            strokeDasharray="12 10"
            opacity={0.24}
          />
          {backdrop.type === 'DATA_GRID' && (
            <g opacity={0.32}>
              {/* Perspective horizontal lines */}
              {Array.from({ length: 12 }).map((_, i) => {
                const p = (i * 80 + gridOffset) / 960;
                const y = horizonY + Math.pow(p, 1.7) * (height - horizonY);
                return (
                  <line
                    key={`h-${i}`}
                    x1={0}
                    y1={y}
                    x2={width}
                    y2={y}
                    stroke={theme.accent_secondary}
                    strokeWidth={1.4}
                  />
                );
              })}
              {/* Perspective vertical rays */}
              {Array.from({ length: 13 }).map((_, i) => {
                const spread = (i - 6) * (width * 0.16);
                return (
                  <line
                    key={`v-${i}`}
                    x1={width * 0.5 + spread * 0.18}
                    y1={horizonY}
                    x2={width * 0.5 + spread * 1.65}
                    y2={height}
                    stroke={theme.accent_primary}
                    strokeWidth={1.3}
                  />
                );
              })}
            </g>
          )}
        </svg>
        <ParticlesLayer
          kind={
            backdrop.particles ??
            (backdrop.type === 'COSMOS_GRADIENT' ? 'STARS' : 'CODE_RAIN')
          }
          theme={theme}
        />
      </AbsoluteFill>
    );
  }

  // TECH_CITY & SUBWAY_TRAIN multi-depth parallax skyline
  const groundY = height * 0.78;
  const farShift = (t * 24 * speed) % 1480;
  const midShift = (t * 58 * speed) % 1460;
  const railY = height * 0.68;
  const orbPulse = 1 + 0.04 * Math.sin(t * 2);

  return (
    <AbsoluteFill>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <defs>
          <linearGradient id="citySkyGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={sky.top} />
            <stop offset="56%" stopColor={sky.mid} />
            <stop offset="100%" stopColor={sky.horizon} />
          </linearGradient>
          <radialGradient id="orbHalo" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={sky.orbColor} stopOpacity="0.95" />
            <stop offset="45%" stopColor={sky.orbGlow} />
            <stop offset="100%" stopColor={sky.orbColor} stopOpacity="0" />
          </radialGradient>
          <linearGradient id="groundGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#12182C" />
            <stop offset="100%" stopColor="#070912" />
          </linearGradient>
        </defs>

        {/* Sky */}
        <rect x={0} y={0} width={width} height={height} fill="url(#citySkyGrad)" />

        {/* Glowing Sun / Moon Orb */}
        <circle
          cx={width * 0.74}
          cy={height * (sky.orbY / 100)}
          r={190 * orbPulse}
          fill="url(#orbHalo)"
        />
        <circle
          cx={width * 0.74}
          cy={height * (sky.orbY / 100)}
          r={64}
          fill={sky.orbColor}
          opacity={0.92}
        />

        {/* Subtle volumetric clouds */}
        {Array.from({ length: 4 }).map((_, i) => {
          const cx = ((i * 380 + t * (12 + i * 4)) % (width + 420)) - 210;
          const cy = height * (0.18 + i * 0.07);
          return (
            <ellipse
              key={`cl-${i}`}
              cx={cx}
              cy={cy}
              rx={140 + i * 25}
              ry={26}
              fill="#FFFFFF"
              opacity={0.07}
            />
          );
        })}

        {/* Far Parallax Skyline (2x tiled for seamless scroll) */}
        {[0, 1480].map((tileOffset) => (
          <g key={`far-${tileOffset}`} transform={`translate(${tileOffset - farShift}, ${groundY})`}>
            {FAR_BUILDINGS.map((b, idx) => (
              <g key={idx}>
                <rect x={b.x} y={-b.h} width={b.w} height={b.h} fill={sky.farBuilding} rx={4} />
                {b.spire && (
                  <g>
                    <line
                      x1={b.x + b.w / 2}
                      y1={-b.h}
                      x2={b.x + b.w / 2}
                      y2={-b.h - 68}
                      stroke={sky.farBuilding}
                      strokeWidth={5}
                    />
                    <circle
                      cx={b.x + b.w / 2}
                      cy={-b.h - 70}
                      r={4}
                      fill="#FF6B8B"
                      opacity={0.4 + 0.6 * Math.abs(Math.sin(t * 3 + idx))}
                    />
                  </g>
                )}
              </g>
            ))}
          </g>
        ))}

        {/* Mid Parallax Skyline with Lit Tech Windows */}
        {[0, 1460].map((tileOffset) => (
          <g key={`mid-${tileOffset}`} transform={`translate(${tileOffset - midShift}, ${groundY})`}>
            {MID_BUILDINGS.map((b, idx) => (
              <g key={idx}>
                <rect
                  x={b.x}
                  y={-b.h}
                  width={b.w}
                  height={b.h}
                  fill={sky.midBuilding}
                  stroke="#222C49"
                  strokeWidth={2}
                  rx={6}
                />
                {/* Neon crown strip */}
                {b.neon && (
                  <rect
                    x={b.x + 12}
                    y={-b.h + 12}
                    width={b.w - 24}
                    height={6}
                    rx={3}
                    fill={b.neon}
                    opacity={0.9}
                  />
                )}
                {/* Window grid */}
                {Array.from({ length: 6 }).map((__, row) =>
                  Array.from({ length: 3 }).map((___, col) => {
                    const lit = deterministicRand(idx * 31 + row * 7 + col) > 0.36;
                    if (!lit) return null;
                    return (
                      <rect
                        key={`${row}-${col}`}
                        x={b.x + 18 + col * ((b.w - 42) / 3)}
                        y={-b.h + 36 + row * 48}
                        width={Math.max(14, (b.w - 64) / 3)}
                        height={18}
                        rx={3}
                        fill={(row + idx) % 3 === 0 ? sky.windowAlt : sky.windowLit}
                        opacity={0.68}
                      />
                    );
                  }),
                )}
              </g>
            ))}
          </g>
        ))}

        {/* Elevated Viaduct Bridge */}
        <g>
          <rect x={0} y={railY} width={width} height={24} fill="#1E2740" />
          <rect x={0} y={railY} width={width} height={4} fill={theme.accent_secondary} opacity={0.8} />
          {Array.from({ length: 7 }).map((_, p) => {
            const px = ((p * 260 - ((t * 95 * speed) % 260)) + width + 260) % (width + 260) - 130;
            return (
              <rect
                key={`pillar-${p}`}
                x={px}
                y={railY + 24}
                width={30}
                height={groundY - railY + 40}
                fill="#141B30"
              />
            );
          })}
        </g>

        {/* Foreground Ground / Roadway */}
        <rect x={0} y={groundY} width={width} height={height - groundY} fill="url(#groundGrad)" />
        <rect x={0} y={groundY} width={width} height={3} fill={theme.accent_primary} opacity={0.55} />

        {/* Subtle Subway Cabin Frame when backdrop is SUBWAY_TRAIN */}
        {backdrop.type === 'SUBWAY_TRAIN' && (
          <g>
            <rect x={0} y={0} width={width} height={height * 0.14} fill="#111626" opacity={0.92} />
            <rect
              x={0}
              y={height * 0.14}
              width={width}
              height={6}
              fill={theme.accent_secondary}
              opacity={0.65}
            />
            {/* Hanging metro grab handles swinging gently */}
            {[0.22, 0.5, 0.78].map((rx, idx) => {
              const swing = Math.sin(t * 2.4 + idx) * 6;
              return (
                <g
                  key={idx}
                  transform={`translate(${width * rx}, ${height * 0.14}) rotate(${swing})`}
                >
                  <line x1={0} y1={0} x2={0} y2={62} stroke="#475569" strokeWidth={5} />
                  <circle cx={0} cy={76} r={18} fill="none" stroke="#CBD5E1" strokeWidth={6} />
                </g>
              );
            })}
          </g>
        )}
      </svg>

      <ParticlesLayer
        kind={
          backdrop.particles ??
          (backdrop.time_of_day === 'NIGHT' || backdrop.time_of_day === 'NEON_NIGHT'
            ? 'STARS'
            : 'BOKEH')
        }
        theme={theme}
      />
    </AbsoluteFill>
  );
};
