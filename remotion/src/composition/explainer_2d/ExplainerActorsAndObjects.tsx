import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type { ExplainerCharacterSpec, ExplainerObjectSpec } from './types';

/**
 * 4. AnimatedCharacter2D — Thick-outlined cartoon guide performing concrete process actions
 * (IDLE, WALK, POINT, INSPECT, OPERATE_VALVE, CARRY, CELEBRATE) synchronized to the scene.
 */
export const AnimatedCharacter2D: React.FC<{
  spec: ExplainerCharacterSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 170 } });

  const rawAction = spec.action ?? 'IDLE';
  const isWalking = rawAction === 'WALK' || rawAction === 'WALKING' || rawAction === 'CARRY';
  const isPointing = rawAction === 'POINT' || rawAction === 'POINTING';
  const isInspecting = rawAction === 'INSPECT' || rawAction === 'INSPECTING';
  const isOperating = rawAction === 'OPERATE_VALVE' || rawAction === 'OPERATING_EQUIPMENT';
  const isExplaining = rawAction === 'EXPLAINING';
  const isReacting = rawAction === 'REACTING' || rawAction === 'CELEBRATE';

  const walkPhase = isWalking ? Math.sin(t * 7.5) : 0;
  const walkTravelPx = rawAction === 'WALKING' ? Math.sin(t * 1.1) * 44 : 0;
  const bobY = isReacting ? -Math.abs(Math.sin(t * 6.5)) * 20 : Math.abs(walkPhase) * -7;
  const legL = walkPhase * 24;
  const legR = -walkPhase * 24;
  const armL = isReacting
    ? -138
    : isOperating
      ? -52 + Math.sin(t * 8.5) * 16
      : isExplaining
        ? -42 + Math.sin(t * 5.2) * 18
        : rawAction === 'CARRY'
          ? -35
          : -walkPhase * 18;
  const armR = isPointing
    ? -78 + Math.sin(t * 4.2) * 7
    : isOperating
      ? -48 - Math.sin(t * 8.5) * 18
      : isExplaining
        ? -54 - Math.sin(t * 5.2) * 20
        : isInspecting
          ? -62 + Math.sin(t * 3.5) * 10
          : isReacting
            ? -142
            : walkPhase * 18;
  const blink = Math.abs(Math.sin(t * 0.9)) > 0.98;
  const mouthOpen = isExplaining ? Math.abs(Math.sin(t * 9)) > 0.45 : isReacting;
  const shirt = spec.shirtColor ?? '#3B82F6';
  const hat = spec.hatStyle ?? 'HARDHAT';
  const flip = spec.facing === 'LEFT' ? -1 : 1;
  const sc = (spec.scale ?? 1.0) * (0.85 + 0.15 * enter);

  const cx = (spec.xPct / 100) * width + walkTravelPx;
  const cy = ((spec.yPct ?? 55) / 100) * height + bobY;

  return (
    <div
      style={{
        position: 'absolute',
        left: cx - 80,
        top: cy - 170,
        width: 160,
        height: 190,
        transform: `scale(${(sc * flip).toFixed(3)}, ${sc.toFixed(3)})`,
        transformOrigin: 'center bottom',
        pointerEvents: 'none',
        zIndex: 35,
      }}
    >
      <svg width={160} height={190} viewBox="0 0 160 190">
        {/* Ground contact shadow */}
        <ellipse cx={80} cy={176} rx={36} ry={9} fill="rgba(0,0,0,0.22)" />

        {/* Legs */}
        <g transform={`translate(68, 128) rotate(${legL.toFixed(1)})`}>
          <rect x={-9} y={0} width={18} height={44} rx={8} fill="#334155" stroke={outlineColor} strokeWidth={3.5} />
          <ellipse cx={4} cy={44} rx={13} ry={7} fill="#1E293B" stroke={outlineColor} strokeWidth={3} />
        </g>
        <g transform={`translate(92, 128) rotate(${legR.toFixed(1)})`}>
          <rect x={-9} y={0} width={18} height={44} rx={8} fill="#334155" stroke={outlineColor} strokeWidth={3.5} />
          <ellipse cx={4} cy={44} rx={13} ry={7} fill="#1E293B" stroke={outlineColor} strokeWidth={3} />
        </g>

        {/* Left Arm */}
        <g transform={`translate(54, 88) rotate(${armL.toFixed(1)})`}>
          <rect x={-8} y={0} width={16} height={42} rx={8} fill={shirt} stroke={outlineColor} strokeWidth={3.5} />
          <circle cx={0} cy={44} r={8} fill="#F9C59B" stroke={outlineColor} strokeWidth={3} />
        </g>

        {/* Torso */}
        <rect x={54} y={76} width={52} height={58} rx={16} fill={shirt} stroke={outlineColor} strokeWidth={4} />
        <rect x={68} y={92} width={24} height={16} rx={4} fill="#FFFFFF" opacity={0.3} />

        {/* Right Arm */}
        <g transform={`translate(106, 88) rotate(${armR.toFixed(1)})`}>
          <rect x={-8} y={0} width={16} height={42} rx={8} fill={shirt} stroke={outlineColor} strokeWidth={3.5} />
          <circle cx={0} cy={44} r={8} fill="#F9C59B" stroke={outlineColor} strokeWidth={3} />
          {isInspecting && (
            <g transform="translate(8, 44)">
              <circle cx={14} cy={0} r={14} fill="#BAE6FD" stroke={outlineColor} strokeWidth={3.5} />
              <line x1={0} y1={0} x2={4} y2={0} stroke={outlineColor} strokeWidth={4} />
            </g>
          )}
          {isOperating && (
            <g transform="translate(6, 44)">
              <rect x={-2} y={-4} width={22} height={8} rx={3} fill="#94A3B8" stroke={outlineColor} strokeWidth={2.5} />
            </g>
          )}
        </g>

        {/* Cartoon Head */}
        <circle cx={80} cy={46} r={30} fill="#F9C59B" stroke={outlineColor} strokeWidth={4} />
        {/* Eyes */}
        {blink ? (
          <>
            <line x1={65} y1={45} x2={74} y2={45} stroke={outlineColor} strokeWidth={3.5} strokeLinecap="round" />
            <line x1={86} y1={45} x2={95} y2={45} stroke={outlineColor} strokeWidth={3.5} strokeLinecap="round" />
          </>
        ) : (
          <>
            <circle cx={70} cy={45} r={4.5} fill={outlineColor} />
            <circle cx={90} cy={45} r={4.5} fill={outlineColor} />
            <circle cx={68.5} y={43.5} r={1.6} fill="#FFFFFF" />
            <circle cx={88.5} y={43.5} r={1.6} fill="#FFFFFF" />
          </>
        )}
        {/* Smile / Animated Talking or Reacting Mouth */}
        {mouthOpen ? (
          <ellipse cx={80} cy={59} rx={8} ry={6} fill="#991B1B" stroke={outlineColor} strokeWidth={2.5} />
        ) : (
          <path d="M 70 57 Q 80 65 90 57" fill="none" stroke={outlineColor} strokeWidth={3.5} strokeLinecap="round" />
        )}
        {isReacting && (
          <g>
            <polygon points="122,18 126,28 136,30 126,33 122,42 118,33 108,30 118,28" fill="#FFD43B" stroke={outlineColor} strokeWidth={2} />
          </g>
        )}

        {/* Hat */}
        {hat === 'HARDHAT' && (
          <g>
            <path d="M 48 34 Q 80 4 112 34 Z" fill="#FFD43B" stroke={outlineColor} strokeWidth={4} />
            <rect x={44} y={31} width={72} height={8} rx={4} fill="#F59E0B" stroke={outlineColor} strokeWidth={3.5} />
          </g>
        )}
        {hat === 'CAP' && (
          <g>
            <path d="M 50 32 Q 80 8 110 32 Z" fill="#22C55E" stroke={outlineColor} strokeWidth={4} />
            <rect x={76} y={28} width={44} height={7} rx={3} fill="#16A34A" stroke={outlineColor} strokeWidth={3} />
          </g>
        )}
        {hat === 'SUNHAT' && (
          <polygon points="36,34 80,8 124,34" fill="#FDE68A" stroke={outlineColor} strokeWidth={4} strokeLinejoin="round" />
        )}
      </svg>
    </div>
  );
};

/**
 * 5. AnimatedObject2D — 14 reusable thick-outlined 2D explainer objects whose appearance & motion
 * dynamically reflect their state (IDLE | ACTIVE | GROWING | WARNING | OPTIMAL).
 */
export const AnimatedObject2D: React.FC<{
  spec: ExplainerObjectSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 180 } });

  const state = spec.state ?? 'ACTIVE';
  const sc = (spec.scale ?? 1.0) * (0.75 + 0.25 * pop);
  const cx = (spec.xPct / 100) * width;
  const cy = (spec.yPct / 100) * height;
  const ol = outlineColor;

  const stateAccent =
    state === 'WARNING'
      ? '#EF4444'
      : state === 'OPTIMAL'
        ? '#22C55E'
        : state === 'GROWING'
          ? '#84CC16'
          : '#38BDF8';

  const renderShape = () => {
    switch (spec.kind) {
      case 'FISH_SCHOOL': {
        const swimX = Math.sin(t * 2.2) * 18;
        return (
          <g transform={`translate(${swimX.toFixed(1)}, 0)`}>
            {[
              [42, 46, 0.95],
              [106, 62, 1.05],
              [66, 86, 0.85],
            ].map(([fx, fy, fs], i) => (
              <g key={i} transform={`translate(${fx}, ${fy + Math.sin(t * 4 + i) * 4}) scale(${fs})`}>
                <polygon points="-28,0 -44,-14 -44,14" fill="#94A3B8" stroke={ol} strokeWidth={3} />
                <ellipse cx={0} cy={0} rx={30} ry={15} fill={state === 'OPTIMAL' ? '#E2E8F0' : '#CBD5E1'} stroke={ol} strokeWidth={3.5} />
                <circle cx={14} cy={-3} r={4} fill={ol} />
                <circle cx={15} cy={-4} r={1.5} fill="#FFFFFF" />
              </g>
            ))}
          </g>
        );
      }
      case 'ALGAE_CLUSTER': {
        const grow = state === 'GROWING' || state === 'OPTIMAL' ? 1 + Math.sin(t * 3) * 0.08 : 0.88;
        return (
          <g transform={`translate(75, 70) scale(${grow.toFixed(3)})`}>
            {[-28, 0, 28, -14, 16].map((ax, i) => (
              <circle
                key={i}
                cx={ax}
                cy={i >= 3 ? -18 : 6}
                r={22}
                fill={state === 'WARNING' ? '#65A30D' : '#4ADE80'}
                stroke={ol}
                strokeWidth={3.5}
              />
            ))}
          </g>
        );
      }
      case 'OXYGEN_BUBBLES': {
        return (
          <g>
            {[0, 1, 2, 3, 4].map((i) => {
              const rise = (t * 45 + i * 24) % 90;
              return (
                <circle
                  key={i}
                  cx={35 + i * 22 + Math.sin(t * 4 + i) * 5}
                  cy={108 - rise}
                  r={8 + (i % 3) * 4}
                  fill="#E0F7FF"
                  stroke="#0284C7"
                  strokeWidth={3}
                />
              );
            })}
            <text x={75} y={32} textAnchor="middle" fontSize={24} fontWeight={800} fill="#FFFFFF" stroke={ol} strokeWidth={4} paintOrder="stroke">
              O₂
            </text>
          </g>
        );
      }
      case 'WATER_PUMP': {
        const spin = state === 'ACTIVE' || state === 'OPTIMAL' ? t * 280 : 0;
        return (
          <g transform="translate(75, 65)">
            <rect x={-48} y={-28} width={96} height={58} rx={12} fill="#0284C7" stroke={ol} strokeWidth={4} />
            <g transform={`rotate(${spin.toFixed(1)})`}>
              <circle cx={0} cy={0} r={20} fill="#E0F2FE" stroke={ol} strokeWidth={3.5} />
              <line x1={-16} y1={0} x2={16} y2={0} stroke={ol} strokeWidth={4} />
              <line x1={0} y1={-16} x2={0} y2={16} stroke={ol} strokeWidth={4} />
            </g>
            <circle cx={34} cy={-16} r={7} fill={stateAccent} stroke={ol} strokeWidth={2.5} />
          </g>
        );
      }
      case 'FILTER_MEDIA': {
        return (
          <g transform="translate(75, 65)">
            <rect x={-52} y={-44} width={104} height={88} rx={10} fill="#F8FAFC" stroke={ol} strokeWidth={4} />
            <rect x={-46} y={-36} width={92} height={22} rx={4} fill="#FCD34D" stroke={ol} strokeWidth={2.5} />
            <rect x={-46} y={-10} width={92} height={22} rx={4} fill="#94A3B8" stroke={ol} strokeWidth={2.5} />
            <rect x={-46} y={16} width={92} height={22} rx={4} fill="#38BDF8" stroke={ol} strokeWidth={2.5} />
          </g>
        );
      }
      case 'CROP_PLANT': {
        const growScale = state === 'OPTIMAL' ? 1.15 : state === 'GROWING' ? 0.95 + Math.sin(t * 2) * 0.08 : 0.78;
        return (
          <g transform={`translate(75, 112) scale(${growScale.toFixed(3)})`}>
            <rect x={-8} y={-68} width={16} height={68} rx={6} fill="#16A34A" stroke={ol} strokeWidth={3.5} />
            <ellipse cx={-28} cy={-50} rx={26} ry={14} transform="rotate(-24 -28 -50)" fill="#4ADE80" stroke={ol} strokeWidth={3.5} />
            <ellipse cx={28} cy={-56} rx={26} ry={14} transform="rotate(24 28 -56)" fill="#4ADE80" stroke={ol} strokeWidth={3.5} />
            <circle cx={0} cy={-78} r={18} fill="#86EFAC" stroke={ol} strokeWidth={3.5} />
            {state === 'OPTIMAL' && <circle cx={14} cy={-72} r={8} fill="#FACC15" stroke={ol} strokeWidth={2.5} />}
          </g>
        );
      }
      case 'SOLAR_PANEL': {
        return (
          <g transform="translate(75, 68)">
            <polygon points="-58,18 -38,-36 58,-36 38,18" fill="#1D4ED8" stroke={ol} strokeWidth={4} strokeLinejoin="round" />
            <line x1={-48} y1={-9} x2={48} y2={-9} stroke="#93C5FD" strokeWidth={3} />
            <line x1={-10} y1={-36} x2={-26} y2={18} stroke="#93C5FD" strokeWidth={3} />
            <line x1={22} y1={-36} x2={6} y2={18} stroke="#93C5FD" strokeWidth={3} />
            <rect x={-10} y={18} width={20} height={28} fill="#64748B" stroke={ol} strokeWidth={3.5} />
          </g>
        );
      }
      case 'SENSOR_GAUGE': {
        const needle = state === 'WARNING' ? -45 : state === 'OPTIMAL' ? 50 : Math.sin(t * 3) * 28;
        return (
          <g transform="translate(75, 68)">
            <circle cx={0} cy={0} r={42} fill="#FFFFFF" stroke={ol} strokeWidth={4.5} />
            <path d="M -28 8 A 28 28 0 0 1 28 8" fill="none" stroke={stateAccent} strokeWidth={8} strokeLinecap="round" />
            <line
              x1={0}
              y1={6}
              x2={Math.sin((needle * Math.PI) / 180) * 24}
              y2={6 - Math.cos((needle * Math.PI) / 180) * 24}
              stroke={ol}
              strokeWidth={4.5}
              strokeLinecap="round"
            />
            <circle cx={0} cy={6} r={6} fill={ol} />
          </g>
        );
      }
      case 'VALVE_WHEEL': {
        const rot = state === 'ACTIVE' ? t * 140 : 0;
        return (
          <g transform={`translate(75, 65) rotate(${rot.toFixed(1)})`}>
            <circle cx={0} cy={0} r={34} fill="none" stroke="#EF4444" strokeWidth={10} />
            <circle cx={0} cy={0} r={34} fill="none" stroke={ol} strokeWidth={3} />
            <line x1={-30} y1={0} x2={30} y2={0} stroke="#EF4444" strokeWidth={7} />
            <line x1={0} y1={-30} x2={0} y2={30} stroke="#EF4444" strokeWidth={7} />
            <circle cx={0} cy={0} r={10} fill="#FFFFFF" stroke={ol} strokeWidth={3.5} />
          </g>
        );
      }
      case 'BIOGAS_DIGESTER':
      case 'STORAGE_TANK': {
        const fillH = state === 'OPTIMAL' ? 54 : state === 'ACTIVE' ? 40 : 24;
        return (
          <g transform="translate(75, 68)">
            <rect x={-46} y={-44} width={92} height={88} rx={22} fill="#E2E8F0" stroke={ol} strokeWidth={4} />
            <rect x={-40} y={40 - fillH} width={80} height={fillH} rx={14} fill={stateAccent} opacity={0.85} />
          </g>
        );
      }
      case 'BATTERY_BANK': {
        return (
          <g transform="translate(75, 68)">
            <rect x={-42} y={-34} width={84} height={72} rx={10} fill="#1E293B" stroke={ol} strokeWidth={4} />
            <rect x={-16} y={-46} width={32} height={12} rx={4} fill="#94A3B8" stroke={ol} strokeWidth={3} />
            <rect x={-32} y={-18} width={64} height={46} rx={6} fill={stateAccent} />
          </g>
        );
      }
      case 'WHEELBARROW': {
        return (
          <g transform="translate(75, 72)">
            <polygon points="-44,-22 36,-22 22,18 -34,18" fill="#D97706" stroke={ol} strokeWidth={4} strokeLinejoin="round" />
            <line x1={-44} y1={-16} x2={-64} y2={-8} stroke={ol} strokeWidth={5} strokeLinecap="round" />
            <circle cx={34} cy={22} r={14} fill="#475569" stroke={ol} strokeWidth={4} />
          </g>
        );
      }
      case 'NUTRIENT_DROP':
      default: {
        const bob = Math.sin(t * 4) * 6;
        return (
          <g transform={`translate(75, ${(65 + bob).toFixed(1)})`}>
            <path d="M 0 -38 Q 32 4 32 18 A 32 32 0 1 1 -32 18 Q -32 4 0 -38 Z" fill={stateAccent} stroke={ol} strokeWidth={4} />
            <circle cx={-10} cy={14} r={6} fill="#FFFFFF" opacity={0.75} />
          </g>
        );
      }
    }
  };

  return (
    <div
      style={{
        position: 'absolute',
        left: cx - 75,
        top: cy - 68,
        width: 150,
        height: 136,
        transform: `scale(${sc.toFixed(3)})`,
        transformOrigin: 'center center',
        pointerEvents: 'none',
        zIndex: 30,
      }}
    >
      <svg width={150} height={136} viewBox="0 0 150 136">
        {renderShape()}
      </svg>
    </div>
  );
};
