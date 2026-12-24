import React from 'react';
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type { ExplainerPalette, ExplainerTransitionKind, ProcessNodeSpec } from './types';

/**
 * M11.1.1 Smooth Scene Transitions (ZERO black borders, ZERO dead empty gaps!).
 * Supports: CAMERA_PAN, CAMERA_ZOOM, OBJECT_TRANSITION, DIAGRAM_TRANSITION, STEP_INDICATOR_TRANSITION.
 */
export const ExplainerSceneTransition: React.FC<{
  kind?: ExplainerTransitionKind;
  palette: ExplainerPalette;
  children: React.ReactNode;
}> = ({ kind = 'CAMERA_PAN', palette, children }) => {
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();
  const inFrames = Math.min(14, Math.floor(durationInFrames / 5));
  const rawP = inFrames > 0 ? interpolate(frame, [0, inFrames], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }) : 1;
  const ease = Easing.out(Easing.cubic)(rawP);

  let transform = 'none';
  let overlay: React.ReactNode = null;

  if (kind === 'CAMERA_PAN') {
    const sc = interpolate(ease, [0, 1], [1.1, 1.0]);
    const tx = interpolate(ease, [0, 1], [width * 0.045, 0]);
    transform = `scale(${sc.toFixed(4)}) translateX(${tx.toFixed(1)}px)`;
  } else if (kind === 'CAMERA_ZOOM') {
    const sc = interpolate(ease, [0, 1], [1.14, 1.0]);
    transform = `scale(${sc.toFixed(4)})`;
  } else if (kind === 'OBJECT_TRANSITION') {
    if (rawP < 0.98) {
      const waveY = interpolate(ease, [0, 1], [0, height * 1.15]);
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden', zIndex: 95 }}>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: waveY,
              height: height * 0.55,
              backgroundColor: '#38BDF8',
              borderTop: `10px solid ${palette.outline}`,
              opacity: interpolate(ease, [0, 0.7, 1], [0.92, 0.65, 0]),
            }}
          />
        </AbsoluteFill>
      );
    }
  } else if (kind === 'DIAGRAM_TRANSITION') {
    if (rawP < 0.98) {
      const sweepX = interpolate(ease, [0, 1], [0, width * 1.08]);
      overlay = (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden', zIndex: 95 }}>
          <div
            style={{
              position: 'absolute',
              top: 0,
              bottom: 0,
              left: sweepX,
              width,
              backgroundColor: palette.accentHighlight,
              borderLeft: `10px solid ${palette.outline}`,
            }}
          />
        </AbsoluteFill>
      );
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: palette.skyTop, overflow: 'hidden' }}>
      <AbsoluteFill style={{ transform, transformOrigin: 'center center' }}>{children}</AbsoluteFill>
      {overlay}
    </AbsoluteFill>
  );
};

/**
 * Persistent Top Step Progress Rail (eliminates dead visual gaps between scene title transitions).
 */
export const StepIndicatorRail: React.FC<{
  currentStep: number;
  totalSteps: number;
  palette: ExplainerPalette;
}> = ({ currentStep, totalSteps, palette }) => {
  const { width, height } = useVideoConfig();
  const count = Math.max(1, Math.min(10, totalSteps));
  const barW = Math.round(width * 0.74);

  return (
    <div
      style={{
        position: 'absolute',
        left: (width - barW) / 2,
        top: Math.round(height * 0.052),
        width: barW,
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        zIndex: 70,
        pointerEvents: 'none',
      }}
    >
      {Array.from({ length: count }).map((_, idx) => {
        const stepNo = idx + 1;
        const done = stepNo < currentStep;
        const active = stepNo === currentStep;
        return (
          <div
            key={idx}
            style={{
              flex: active ? 2.2 : 1,
              height: active ? 12 : 9,
              borderRadius: 99,
              backgroundColor: active ? palette.accentHighlight : done ? '#4ADE80' : 'rgba(255,255,255,0.65)',
              border: `2.5px solid ${palette.outline}`,
            }}
          />
        );
      })}
    </div>
  );
};

/**
 * Composition Preset 3: TOP_DOWN_PROCESS — Genuine 90° Bird's-Eye Architectural Blueprint View!
 */
export const TopDownProcessStage: React.FC<{
  palette: ExplainerPalette;
  waterState?: string;
}> = ({ palette, waterState = 'CLEAN' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const ol = palette.outline;
  const waterCol = waterState === 'TURBID' ? '#7C8A4B' : waterState === 'FILTERING' ? '#4EA8B8' : '#38BDF8';

  return (
    <AbsoluteFill style={{ backgroundColor: '#69B352', overflow: 'hidden', pointerEvents: 'none' }}>
      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        {/* Architectural ground paving + garden plots seen from directly above */}
        <rect x={44} y={Math.round(height * 0.3)} width={width - 88} height={Math.round(height * 0.43)} rx={32} fill="#E2D3BE" stroke={ol} strokeWidth={5} />

        {/* Top-left: Input / Filter Chamber (Top-Down) */}
        <rect x={92} y={Math.round(height * 0.34)} width={260} height={190} rx={22} fill="#94A3B8" stroke={ol} strokeWidth={5} />
        <rect x={114} y={Math.round(height * 0.355)} width={216} height={135} rx={14} fill="#FCD34D" stroke={ol} strokeWidth={4} />
        <text x={222} y={Math.round(height * 0.4)} textAnchor="middle" fontSize={26} fontWeight={800} fill={ol}>KHOANG LỌC</text>

        {/* Top-right: Solar Roof Array (Top-Down) */}
        <rect x={width - 352} y={Math.round(height * 0.34)} width={260} height={190} rx={22} fill="#1E3A8A" stroke={ol} strokeWidth={5} />
        {[0, 1, 2].map((i) => (
          <line key={i} x1={width - 340} y1={Math.round(height * 0.36) + i * 58} x2={width - 104} y2={Math.round(height * 0.36) + i * 58} stroke="#60A5FA" strokeWidth={3.5} opacity={0.65} />
        ))}
        <rect x={width - 338} y={Math.round(height * 0.375)} width={232} height={46} rx={12} fill="#0F172A" fillOpacity={0.86} stroke="#93C5FD" strokeWidth={2.5} />
        <text x={width - 222} y={Math.round(height * 0.391)} textAnchor="middle" fontSize={22} fontWeight={800} fill="#FFFFFF">MÁI PIN MẶT TRỜI</text>

        {/* Center-bottom: Main Circular Bio-Basin (Top-Down) */}
        <circle cx={width * 0.5} cy={height * 0.59} r={195} fill="#CBD5E1" stroke={ol} strokeWidth={6} />
        <circle cx={width * 0.5} cy={height * 0.59} r={172} fill={waterCol} stroke={ol} strokeWidth={5} />
        {/* Concentric animated water ripples */}
        <circle cx={width * 0.5} cy={height * 0.59} r={65 + ((frame * 1.4) % 95)} fill="none" stroke="#FFFFFF" strokeWidth={4} opacity={0.55} />
        <circle cx={width * 0.5} cy={height * 0.59} r={25 + ((frame * 1.4 + 45) % 95)} fill="none" stroke="#FFFFFF" strokeWidth={3.5} opacity={0.45} />

        {/* Overhead animated flow channels connecting chambers */}
        <path
          d={`M 222 ${height * 0.44} L 222 ${height * 0.59} L ${width * 0.5 - 175} ${height * 0.59}`}
          fill="none"
          stroke={ol}
          strokeWidth={24}
          strokeLinejoin="round"
        />
        <path
          d={`M 222 ${height * 0.44} L 222 ${height * 0.59} L ${width * 0.5 - 175} ${height * 0.59}`}
          fill="none"
          stroke="#38BDF8"
          strokeWidth={12}
          strokeDasharray="22 14"
          strokeDashoffset={-(frame * 3)}
          strokeLinejoin="round"
        />
        <path
          d={`M ${width * 0.5 + 175} ${height * 0.59} L ${width - 222} ${height * 0.59} L ${width - 222} ${height * 0.44}`}
          fill="none"
          stroke={ol}
          strokeWidth={24}
          strokeLinejoin="round"
        />
        <path
          d={`M ${width * 0.5 + 175} ${height * 0.59} L ${width - 222} ${height * 0.59} L ${width - 222} ${height * 0.44}`}
          fill="none"
          stroke="#4ADE80"
          strokeWidth={12}
          strokeDasharray="22 14"
          strokeDashoffset={-(frame * 3)}
          strokeLinejoin="round"
        />

        {/* Surrounding top-down green tree crowns */}
        {[
          [110, height * 0.72],
          [width - 110, height * 0.72],
          [width * 0.5, height * 0.33],
        ].map(([tx, ty], i) => (
          <g key={i} transform={`translate(${tx}, ${ty}) scale(${(1 + Math.sin(t * 2 + i) * 0.03).toFixed(3)})`}>
            <circle cx={0} cy={0} r={46} fill="#3F9A41" stroke={ol} strokeWidth={4.5} />
            <circle cx={-12} cy={-10} r={24} fill="#5EC258" />
          </g>
        ))}

        {/* Quiet lower ground band for mobile-readable captions */}
        <rect x={0} y={Math.round(height * 0.74)} width={width} height={Math.round(height * 0.26)} fill={palette.soilBody} stroke={ol} strokeWidth={5} />
      </svg>
    </AbsoluteFill>
  );
};

/**
 * Composition Preset 4: EQUIPMENT_CLOSEUP — Focused Blueprint Macro Stage for Hero Mechanism!
 */
export const EquipmentCloseupStage: React.FC<{
  palette: ExplainerPalette;
}> = ({ palette }) => {
  const { width, height } = useVideoConfig();
  const ol = palette.outline;

  return (
    <AbsoluteFill style={{ backgroundColor: '#E8F4FD', overflow: 'hidden', pointerEvents: 'none' }}>
      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        {/* Clean technical blueprint grid */}
        {Array.from({ length: 14 }).map((_, i) => (
          <line key={`v${i}`} x1={i * (width / 12)} y1={0} x2={i * (width / 12)} y2={height * 0.74} stroke="#93C5FD" strokeWidth={2} opacity={0.45} />
        ))}
        {Array.from({ length: 18 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={i * 90} x2={width} y2={i * 90} stroke="#93C5FD" strokeWidth={2} opacity={0.45} />
        ))}

        {/* Magnified hero equipment pedestal spotlight */}
        <circle cx={width * 0.54} cy={height * 0.53} r={275} fill="#FFFFFF" stroke={ol} strokeWidth={6} />
        <circle cx={width * 0.54} cy={height * 0.53} r={248} fill="#F0F9FF" stroke="#38BDF8" strokeWidth={4} strokeDasharray="16 12" />

        {/* Quiet lower caption band */}
        <rect x={0} y={Math.round(height * 0.73)} width={width} height={Math.round(height * 0.27)} fill="#1E293B" stroke={ol} strokeWidth={6} />
      </svg>
    </AbsoluteFill>
  );
};

/**
 * Composition Preset 5: FULL_PROCESS_DIAGRAM — Clean Circular Closed-Loop System Infographic!
 */
export const FullProcessDiagramStage: React.FC<{
  palette: ExplainerPalette;
  nodes?: ProcessNodeSpec[];
}> = ({ palette, nodes }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const ol = palette.outline;
  const cx = width / 2;
  const cy = height * 0.51;
  const radius = Math.min(width, height) * 0.29;
  const list: ProcessNodeSpec[] =
    nodes && nodes.length >= 3
      ? nodes
      : [
          { id: '1', label: '1. Thu gom', color: '#F59E0B', active: true },
          { id: '2', label: '2. Lọc 3 tầng', color: '#38BDF8', active: true },
          { id: '3', label: '3. Vi sinh', color: '#4ADE80', active: true },
          { id: '4', label: '4. Sục Oxy', color: '#0EA5E9', active: true },
          { id: '5', label: '5. Điện sạch', color: '#FACC15', active: true },
          { id: '6', label: '6. Tái sử dụng', color: '#22C55E', active: true },
        ];

  const pulseAng = (frame / fps) * 0.85;

  return (
    <AbsoluteFill style={{ backgroundColor: '#DFF2FE', overflow: 'hidden', pointerEvents: 'none' }}>
      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        {/* Main outer animated cycle track */}
        <circle cx={cx} cy={cy} r={radius} fill="none" stroke={ol} strokeWidth={20} />
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="none"
          stroke="#38BDF8"
          strokeWidth={11}
          strokeDasharray="24 16"
          strokeDashoffset={-(frame * 3.2)}
        />

        {/* Center eco-loop emblem */}
        <circle cx={cx} cy={cy} r={108} fill="#FFFFFF" stroke={ol} strokeWidth={5} />
        <text x={cx} y={cy - 10} textAnchor="middle" fontSize={30} fontWeight={900} fill={ol}>KHÉP KÍN</text>
        <text x={cx} y={cy + 28} textAnchor="middle" fontSize={24} fontWeight={800} fill="#16A34A">TUẦN HOÀN</text>

        {/* Traveling glowing flow orb */}
        <circle
          cx={cx + Math.cos(pulseAng) * radius}
          cy={cy + Math.sin(pulseAng) * radius}
          r={18}
          fill="#FFD43B"
          stroke={ol}
          strokeWidth={4}
        />

        {/* Process step nodes around loop */}
        {list.map((nd, idx) => {
          const ang = -Math.PI / 2 + (idx / list.length) * Math.PI * 2;
          const nx = cx + Math.cos(ang) * radius;
          const ny = cy + Math.sin(ang) * radius;
          const sp = spring({ frame: Math.max(0, frame - idx * 4), fps, config: { damping: 13, stiffness: 170 } });
          return (
            <g key={nd.id} transform={`translate(${nx.toFixed(1)}, ${ny.toFixed(1)}) scale(${(0.75 + 0.25 * sp).toFixed(3)})`}>
              <rect x={-112} y={-34} width={224} height={68} rx={18} fill={nd.color ?? '#FFFFFF'} stroke={ol} strokeWidth={4.5} />
              <text x={0} y={10} textAnchor="middle" fontSize={24} fontWeight={900} fill={ol}>
                {nd.label}
              </text>
            </g>
          );
        })}

        {/* Quiet lower caption band */}
        <rect x={0} y={Math.round(height * 0.73)} width={width} height={Math.round(height * 0.27)} fill={palette.soilBody} stroke={ol} strokeWidth={5} />
      </svg>
    </AbsoluteFill>
  );
};
