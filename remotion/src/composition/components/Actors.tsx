import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type {
  DeveloperMood,
  DeveloperPose,
  IconKind,
  MotionActorSpec,
  MotionThemeSpec,
} from '../types';

const MovingTrainView: React.FC<{
  direction: 'LTR' | 'RTL';
  speed: number;
  trackYPct: number;
  styleVariant: 'METRO_CYBER' | 'SHINKANSEN';
  theme: MotionThemeSpec;
}> = ({ direction, speed, trackYPct, styleVariant, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;

  const trainW = 920;
  const travelRange = width + trainW + 260;
  const rawProgress = (t * 290 * speed) % travelRange;
  const x = direction === 'LTR' ? rawProgress - trainW - 80 : width + 80 - rawProgress;
  const y = height * (trackYPct / 100);
  const bodyColor = styleVariant === 'SHINKANSEN' ? '#E6EEF8' : '#1E2742';
  const stripeColor = theme.accent_secondary || '#55B8C8';
  const accentColor = theme.accent_primary || '#8B7CFF';

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <defs>
          <linearGradient id="headlightBeam" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#FFF7D6" stopOpacity="0.65" />
            <stop offset="100%" stopColor="#FFF7D6" stopOpacity="0" />
          </linearGradient>
        </defs>

        <g
          transform={
            direction === 'LTR'
              ? `translate(${x}, ${y})`
              : `translate(${x + trainW}, ${y}) scale(-1, 1)`
          }
        >
          {/* Dynamic speed streak behind train */}
          <line x1={-160} y1={-46} x2={20} y2={-46} stroke={stripeColor} strokeWidth={3} opacity={0.4} />
          <line x1={-220} y1={-22} x2={10} y2={-22} stroke={accentColor} strokeWidth={2.5} opacity={0.35} />

          {/* 3 Connected Cars */}
          {[0, 300, 600].map((carX, idx) => {
            const isLead = idx === 2;
            return (
              <g key={idx} transform={`translate(${carX}, 0)`}>
                {/* Coupler */}
                {idx > 0 && <rect x={-16} y={-44} width={20} height={32} rx={3} fill="#0F172A" />}
                {/* Main Car Hull */}
                {isLead ? (
                  <path
                    d="M 0 -74 L 245 -74 C 282 -74 308 -44 316 -14 L 316 -4 L 0 -4 Z"
                    fill={bodyColor}
                    stroke={stripeColor}
                    strokeWidth={2.5}
                  />
                ) : (
                  <rect
                    x={0}
                    y={-74}
                    width={284}
                    height={70}
                    rx={10}
                    fill={bodyColor}
                    stroke="#334155"
                    strokeWidth={2}
                  />
                )}
                {/* Glowing neon body stripe */}
                <rect x={8} y={-24} width={isLead ? 294 : 268} height={7} rx={3} fill={stripeColor} />
                <rect x={8} y={-14} width={isLead ? 286 : 268} height={3} rx={2} fill={accentColor} />

                {/* Illuminated Passenger Windows */}
                {[24, 84, 144, 204].map((wx, wi) => (
                  <rect
                    key={wi}
                    x={wx}
                    y={-62}
                    width={46}
                    height={28}
                    rx={6}
                    fill="#FFEAB6"
                    opacity={0.88}
                  />
                ))}

                {/* Undercarriage Wheels */}
                <circle cx={58} cy={-2} r={8} fill="#0F172A" stroke="#64748B" strokeWidth={2} />
                <circle cx={225} cy={-2} r={8} fill="#0F172A" stroke="#64748B" strokeWidth={2} />

                {/* Lead Car Headlight & Volumetric Beam */}
                {isLead && (
                  <g>
                    <circle cx={308} cy={-24} r={7} fill="#FFFBEB" />
                    <polygon
                      points="312,-30 560,-78 560,24 312,-14"
                      fill="url(#headlightBeam)"
                    />
                  </g>
                )}
              </g>
            );
          })}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

const DeveloperCharacterView: React.FC<{
  pose: DeveloperPose;
  position: 'CENTER' | 'LEFT' | 'RIGHT' | 'BOTTOM_CENTER';
  scale: number;
  mood: DeveloperMood;
  hoodieColor: string;
  theme: MotionThemeSpec;
}> = ({ pose, position, scale, mood, hoodieColor, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 120 } });
  const bob = Math.sin(t * 3.4) * 5;
  const typingL = Math.sin(t * 16) * 5;
  const typingR = Math.cos(t * 16) * 5;
  const blink = frame % 115 > 110 ? 0.15 : 1;

  const baseX =
    position === 'LEFT'
      ? width * 0.28
      : position === 'RIGHT'
        ? width * 0.72
        : width * 0.5;
  const baseY =
    position === 'BOTTOM_CENTER'
      ? height * 0.77
      : height > width
        ? height * 0.66
        : height * 0.68;

  const effectiveScale = scale * (height > width ? 1.15 : 1.0) * interpolate(enter, [0, 1], [0.85, 1]);
  const armWave = pose === 'DEPLOY_CELEBRATE' ? Math.sin(t * 8) * 14 : 0;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <g
          transform={`translate(${baseX}, ${baseY + bob}) scale(${effectiveScale})`}
          opacity={enter}
        >
          {/* Soft cinematic rim shadow under character */}
          <ellipse cx={0} cy={135} rx={115} ry={22} fill="#050811" opacity={0.55} />

          {/* Legs / Seated Lower Body */}
          {pose === 'CODING' || pose === 'DEBUGGING' ? (
            <g>
              {/* Gaming / Studio Chair Backrest */}
              <rect x={-74} y={-95} width={148} height={180} rx={36} fill="#1A2135" stroke="#303B5A" strokeWidth={4} />
              <rect x={-16} y={76} width={32} height={58} fill="#25304B" />
              <rect x={-64} y={124} width={128} height={14} rx={7} fill="#334155" />
            </g>
          ) : (
            <g>
              {/* Legs with subtle walk/stance */}
              <rect
                x={-36}
                y={58}
                width={26}
                height={76}
                rx={12}
                fill="#1E293B"
                transform={pose === 'WALKING' ? `rotate(${Math.sin(t * 7) * 14} -23 58)` : undefined}
              />
              <rect
                x={10}
                y={58}
                width={26}
                height={76}
                rx={12}
                fill="#1E293B"
                transform={pose === 'WALKING' ? `rotate(${-Math.sin(t * 7) * 14} 23 58)` : undefined}
              />
              {/* Sneakers */}
              <rect x={-42} y={122} width={38} height={16} rx={8} fill="#E2E8F0" />
              <rect x={6} y={122} width={38} height={16} rx={8} fill="#E2E8F0" />
            </g>
          )}

          {/* Backpack strap when commuting/walking */}
          {(pose === 'COMMUTE' || pose === 'WALKING') && (
            <rect x={-64} y={-48} width={128} height={106} rx={28} fill="#161D2F" stroke="#334155" strokeWidth={3} />
          )}

          {/* Developer Hoodie Torso */}
          <path
            d="M -58 -40 C -58 -68 58 -68 58 -40 L 66 66 C 66 80 -66 80 -66 66 Z"
            fill={hoodieColor}
            stroke="#FFFFFF"
            strokeOpacity={0.14}
            strokeWidth={3}
          />
          {/* Hoodie Collar & Strings */}
          <path d="M -26 -50 Q 0 -30 26 -50" fill="none" stroke="#0F172A" strokeWidth={8} strokeLinecap="round" />
          <line x1={-12} y1={-38} x2={-14} y2={6} stroke="#E2E8F0" strokeWidth={3} strokeLinecap="round" />
          <line x1={12} y1={-38} x2={14} y2={6} stroke="#E2E8F0" strokeWidth={3} strokeLinecap="round" />
          {/* Subtle code badge on chest */}
          <text
            x={0}
            y={20}
            textAnchor="middle"
            fill="#FFFFFF"
            opacity={0.75}
            fontFamily="Source Code Pro, monospace"
            fontSize={16}
            fontWeight={700}
          >
            {'</>'}
          </text>

          {/* Neck & Head */}
          <rect x={-14} y={-76} width={28} height={26} rx={8} fill="#F2C6A0" />
          <circle cx={0} cy={-112} r={48} fill="#F7D0AE" />

          {/* Stylized Dark Hair */}
          <path
            d="M -48 -118 C -52 -166 52 -166 48 -118 C 36 -138 14 -144 -14 -138 C -32 -134 -42 -126 -48 -118 Z"
            fill="#141827"
          />

          {/* Over-Ear Studio Headphones */}
          <path
            d="M -52 -114 C -52 -174 52 -174 52 -114"
            fill="none"
            stroke="#27314A"
            strokeWidth={9}
            strokeLinecap="round"
          />
          <rect x={-58} y={-126} width={16} height={32} rx={8} fill={theme.accent_secondary} />
          <rect x={42} y={-126} width={16} height={32} rx={8} fill={theme.accent_secondary} />

          {/* Glasses with Subtle Cyan Screen Reflection */}
          <rect x={-34} y={-122} width={28} height={20} rx={6} fill="#0F172A" fillOpacity={0.22} stroke="#1E293B" strokeWidth={3.5} />
          <rect x={6} y={-122} width={28} height={20} rx={6} fill="#0F172A" fillOpacity={0.22} stroke="#1E293B" strokeWidth={3.5} />
          <line x1={-6} y1={-112} x2={6} y2={-112} stroke="#1E293B" strokeWidth={3.5} />

          {/* Eyes (animated blink) */}
          <ellipse cx={-20} cy={-112} rx={4} ry={4.5 * blink} fill="#111827" />
          <ellipse cx={20} cy={-112} rx={4} ry={4.5 * blink} fill="#111827" />

          {/* Expression Mouth */}
          {mood === 'HAPPY' || mood === 'EXCITED' || pose === 'DEPLOY_CELEBRATE' ? (
            <path d="M -14 -88 Q 0 -74 14 -88" fill="none" stroke="#8C4A32" strokeWidth={4} strokeLinecap="round" />
          ) : mood === 'TIRED' ? (
            <line x1={-10} y1={-84} x2={10} y2={-84} stroke="#8C4A32" strokeWidth={3.5} strokeLinecap="round" />
          ) : (
            <path d="M -10 -86 Q 0 -80 10 -86" fill="none" stroke="#8C4A32" strokeWidth={3.5} strokeLinecap="round" />
          )}

          {/* Arms & Pose Props */}
          {pose === 'DEPLOY_CELEBRATE' ? (
            <g>
              <path
                d={`M -54 -28 Q -105 ${-85 + armWave} -82 ${-148 + armWave}`}
                stroke={hoodieColor}
                strokeWidth={22}
                strokeLinecap="round"
                fill="none"
              />
              <circle cx={-82} cy={-152 + armWave} r={12} fill="#F7D0AE" />
              <path
                d={`M 54 -28 Q 105 ${-85 - armWave} 82 ${-148 - armWave}`}
                stroke={hoodieColor}
                strokeWidth={22}
                strokeLinecap="round"
                fill="none"
              />
              <circle cx={82} cy={-152 - armWave} r={12} fill="#F7D0AE" />
              {/* Green deploy checkmark aura */}
              <circle cx={0} cy={-196} r={26} fill="#47C992" opacity={0.92} />
              <path d="M -10 -196 L -2 -188 L 12 -204" stroke="#08131A" strokeWidth={5} fill="none" strokeLinecap="round" strokeLinejoin="round" />
            </g>
          ) : pose === 'COFFEE_BREAK' ? (
            <g>
              <path d="M -54 -20 Q -76 20 -42 36" stroke={hoodieColor} strokeWidth={20} strokeLinecap="round" fill="none" />
              <path d="M 54 -20 Q 82 14 48 26" stroke={hoodieColor} strokeWidth={20} strokeLinecap="round" fill="none" />
              {/* Warm Coffee Cup held in hands */}
              <g transform="translate(22, 2)">
                <rect x={0} y={0} width={36} height={42} rx={6} fill="#F8FAFC" />
                <rect x={0} y={14} width={36} height={14} fill="#D97706" />
                <path d={`M 12 -6 Q ${12 + Math.sin(t * 3) * 5} -22 16 -34`} stroke="#F8FAFC" strokeWidth={3} fill="none" opacity={0.65} />
              </g>
            </g>
          ) : (
            <g>
              {/* Typing / Holding Laptop */}
              <path
                d={`M -54 -24 Q -84 18 -38 ${34 + typingL}`}
                stroke={hoodieColor}
                strokeWidth={20}
                strokeLinecap="round"
                fill="none"
              />
              <path
                d={`M 54 -24 Q 84 18 38 ${34 + typingR}`}
                stroke={hoodieColor}
                strokeWidth={20}
                strokeLinecap="round"
                fill="none"
              />
              <circle cx={-36} cy={34 + typingL} r={10} fill="#F7D0AE" />
              <circle cx={36} cy={34 + typingR} r={10} fill="#F7D0AE" />

              {/* Sleek Glowing Laptop in Front */}
              {(pose === 'CODING' || pose === 'DEBUGGING' || pose === 'COMMUTE') && (
                <g transform="translate(-72, 26)">
                  <rect
                    x={0}
                    y={0}
                    width={144}
                    height={84}
                    rx={10}
                    fill="#111827"
                    stroke={pose === 'DEBUGGING' ? '#F59E0B' : theme.accent_secondary}
                    strokeWidth={3}
                  />
                  {/* Glowing logo dot */}
                  <circle
                    cx={72}
                    cy={42}
                    r={11}
                    fill={pose === 'DEBUGGING' ? '#F59E0B' : theme.accent_primary}
                    opacity={0.85}
                  />
                  <rect x={-16} y={82} width={176} height={10} rx={5} fill="#475569" />
                </g>
              )}
            </g>
          )}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

const CodeTerminalCardView: React.FC<{
  lines: string[];
  accentLabel?: string;
  position: 'TOP' | 'MIDDLE' | 'LOWER';
  theme: MotionThemeSpec;
}> = ({ lines, accentLabel, position, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const enter = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 16, stiffness: 130 } });

  const isPortrait = height > width;
  const cardW = isPortrait ? width * 0.86 : width * 0.44;
  const topPx =
    position === 'TOP'
      ? isPortrait
        ? height * 0.30
        : height * 0.24
      : position === 'LOWER'
        ? height * 0.58
        : height * 0.38;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none', alignItems: 'center' }}>
      <div
        style={{
          position: 'absolute',
          top: topPx,
          width: cardW,
          borderRadius: 20,
          background: 'rgba(15, 20, 32, 0.88)',
          border: `2px solid ${theme.accent_secondary}66`,
          boxShadow: '0 24px 64px rgba(0, 0, 0, 0.55)',
          padding: '18px 24px 22px',
          transform: `translateY(${interpolate(enter, [0, 1], [34, 0])}px) scale(${interpolate(enter, [0, 1], [0.95, 1])})`,
          opacity: enter,
          backdropFilter: 'blur(8px)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 14,
            borderBottom: '1px solid rgba(255,255,255,0.08)',
            paddingBottom: 10,
          }}
        >
          <div style={{ display: 'flex', gap: 8 }}>
            <span style={{ width: 12, height: 12, borderRadius: 99, background: '#FF5F56' }} />
            <span style={{ width: 12, height: 12, borderRadius: 99, background: '#FFBD2E' }} />
            <span style={{ width: 12, height: 12, borderRadius: 99, background: '#27C93F' }} />
          </div>
          {accentLabel && (
            <span
              style={{
                fontFamily: "'Source Code Pro', monospace",
                fontSize: 18,
                color: theme.accent_secondary,
                fontWeight: 600,
              }}
            >
              {accentLabel}
            </span>
          )}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {lines.slice(0, 6).map((line, i) => {
            const revealFrame = 14 + i * 11;
            const visibleChars = Math.max(0, Math.floor((frame - revealFrame) * 2.2));
            const shown = line.slice(0, visibleChars);
            const isSuccess = line.includes('✓') || line.toLowerCase().includes('pass') || line.toLowerCase().includes('deploy');
            const isWarn = line.toLowerCase().includes('error') || line.toLowerCase().includes('bug');
            return (
              <div
                key={i}
                style={{
                  fontFamily: "'Source Code Pro', monospace",
                  fontSize: isPortrait ? 22 : 20,
                  lineHeight: 1.45,
                  color: isSuccess ? '#47C992' : isWarn ? '#F59E0B' : '#E2E8F0',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {shown}
                {i === Math.min(lines.length - 1, Math.floor(Math.max(0, frame - 14) / 11)) &&
                  frame % 18 < 9 && (
                    <span style={{ color: theme.accent_primary }}>▌</span>
                  )}
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const ProgressMetricCardView: React.FC<{
  label: string;
  value: string;
  progressPct: number;
  theme: MotionThemeSpec;
}> = ({ label, value, progressPct, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const enter = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 110 } });
  const fillPct = interpolate(enter, [0, 1], [0, Math.max(0, Math.min(100, progressPct))]);
  const isPortrait = height > width;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none', alignItems: 'center' }}>
      <div
        style={{
          position: 'absolute',
          top: isPortrait ? height * 0.37 : height * 0.44,
          width: isPortrait ? width * 0.78 : width * 0.36,
          padding: '20px 24px',
          borderRadius: 18,
          background: 'rgba(17, 22, 36, 0.88)',
          border: `1.5px solid ${theme.accent_primary}66`,
          opacity: enter,
          transform: `translateY(${interpolate(enter, [0, 1], [24, 0])}px)`,
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 12 }}>
          <span style={{ fontFamily: "'Be Vietnam Pro', sans-serif", fontSize: 22, color: theme.text_muted }}>
            {label}
          </span>
          <span
            style={{
              fontFamily: "'Source Code Pro', monospace",
              fontSize: 30,
              fontWeight: 700,
              color: theme.accent_secondary,
            }}
          >
            {value}
          </span>
        </div>
        <div style={{ width: '100%', height: 12, borderRadius: 99, background: '#1F2937', overflow: 'hidden' }}>
          <div
            style={{
              width: `${fillPct}%`,
              height: '100%',
              borderRadius: 99,
              background: `linear-gradient(90deg, ${theme.accent_primary}, ${theme.accent_secondary})`,
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

function renderIconSymbol(icon: IconKind, color: string): React.ReactNode {
  switch (icon) {
    case 'CODE':
      return (
        <text x={0} y={10} textAnchor="middle" fill={color} fontFamily="Source Code Pro, monospace" fontSize={28} fontWeight={700}>
          {'</>'}
        </text>
      );
    case 'TERMINAL':
      return (
        <text x={0} y={10} textAnchor="middle" fill={color} fontFamily="Source Code Pro, monospace" fontSize={28} fontWeight={700}>
          {'>_'}
        </text>
      );
    case 'GIT':
      return (
        <g stroke={color} strokeWidth={3.5} fill="none">
          <circle cx={-10} cy={-10} r={5} />
          <circle cx={10} cy={-10} r={5} />
          <circle cx={-10} cy={12} r={5} />
          <line x1={-10} y1={-5} x2={-10} y2={7} />
          <path d="M 10 -5 C 10 4 -10 2 -10 7" />
        </g>
      );
    case 'COFFEE':
      return (
        <g stroke={color} strokeWidth={3} fill="none">
          <rect x={-12} y={-8} width={20} height={20} rx={4} />
          <path d="M 8 -4 C 16 -4 16 8 8 8" />
          <line x1={-6} y1={-16} x2={-6} y2={-12} />
          <line x1={2} y1={-16} x2={2} y2={-12} />
        </g>
      );
    case 'BUG':
      return (
        <g stroke="#F59E0B" strokeWidth={3} fill="none">
          <ellipse cx={0} cy={2} rx={10} ry={13} />
          <line x1={-15} y1={-4} x2={-10} y2={-2} />
          <line x1={15} y1={-4} x2={10} y2={-2} />
          <line x1={-16} y1={6} x2={-10} y2={6} />
          <line x1={16} y1={6} x2={10} y2={6} />
        </g>
      );
    case 'ROCKET':
      return (
        <g stroke="#47C992" strokeWidth={3} fill="none">
          <path d="M 0 -18 C 12 -8 12 8 6 14 L -6 14 C -12 8 -12 -8 0 -18 Z" />
          <circle cx={0} cy={-3} r={3.5} fill="#47C992" />
        </g>
      );
    case 'CLOCK':
      return (
        <g stroke={color} strokeWidth={3} fill="none">
          <circle cx={0} cy={0} r={14} />
          <line x1={0} y1={0} x2={0} y2={-8} />
          <line x1={0} y1={0} x2={7} y2={3} />
        </g>
      );
    case 'CPU':
      return (
        <g stroke={color} strokeWidth={3} fill="none">
          <rect x={-10} y={-10} width={20} height={20} rx={3} />
          <rect x={-4} y={-4} width={8} height={8} fill={color} />
        </g>
      );
    case 'CHECK':
    default:
      return (
        <path d="M -11 1 L -3 9 L 12 -8" stroke="#47C992" strokeWidth={4} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      );
  }
}

const FloatingIconsView: React.FC<{ icons: IconKind[]; theme: MotionThemeSpec }> = ({
  icons,
  theme,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 110 } });

  const anchors = [
    { x: 0.16, y: 0.42 },
    { x: 0.84, y: 0.40 },
    { x: 0.14, y: 0.60 },
    { x: 0.86, y: 0.58 },
    { x: 0.24, y: 0.30 },
    { x: 0.78, y: 0.31 },
  ];

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        {icons.slice(0, 6).map((icon, idx) => {
          const anchor = anchors[idx % anchors.length];
          const cx = width * anchor.x + Math.cos(t * 1.4 + idx) * 14;
          const cy = height * anchor.y + Math.sin(t * 1.9 + idx * 1.7) * 18;
          const color = idx % 2 === 0 ? theme.accent_secondary : theme.accent_primary;
          return (
            <g key={`${icon}-${idx}`} transform={`translate(${cx}, ${cy}) scale(${enter})`} opacity={0.92}>
              <circle
                cx={0}
                cy={0}
                r={36}
                fill="rgba(16, 22, 36, 0.82)"
                stroke={color}
                strokeWidth={2.5}
              />
              {renderIconSymbol(icon, color)}
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

export const SceneActorsLayer: React.FC<{
  actors?: MotionActorSpec[];
  theme: MotionThemeSpec;
}> = ({ actors, theme }) => {
  if (!actors || actors.length === 0) return null;
  return (
    <>
      {actors.map((actor, idx) => {
        if (actor.kind === 'MOVING_TRAIN') {
          return (
            <MovingTrainView
              key={idx}
              direction={actor.direction ?? 'LTR'}
              speed={actor.speed ?? 1.0}
              trackYPct={actor.track_y_pct ?? 68}
              styleVariant={actor.style ?? 'METRO_CYBER'}
              theme={theme}
            />
          );
        }
        if (actor.kind === 'DEVELOPER_CHARACTER') {
          return (
            <DeveloperCharacterView
              key={idx}
              pose={actor.pose}
              position={actor.position ?? 'BOTTOM_CENTER'}
              scale={actor.scale ?? 1.0}
              mood={actor.mood ?? 'FOCUSED'}
              hoodieColor={actor.hoodie_color ?? theme.accent_primary}
              theme={theme}
            />
          );
        }
        if (actor.kind === 'CODE_TERMINAL_CARD') {
          return (
            <CodeTerminalCardView
              key={idx}
              lines={actor.lines}
              accentLabel={actor.accent_label}
              position={actor.position ?? 'MIDDLE'}
              theme={theme}
            />
          );
        }
        if (actor.kind === 'PROGRESS_METRIC_CARD') {
          return (
            <ProgressMetricCardView
              key={idx}
              label={actor.label}
              value={actor.value}
              progressPct={actor.progress_pct}
              theme={theme}
            />
          );
        }
        if (actor.kind === 'FLOATING_ICONS') {
          return <FloatingIconsView key={idx} icons={actor.icons} theme={theme} />;
        }
        return null;
      })}
    </>
  );
};
