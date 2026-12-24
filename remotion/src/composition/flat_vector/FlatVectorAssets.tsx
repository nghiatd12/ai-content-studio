import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type { FlatAssetInstanceSpec } from './types';

export interface FlatAssetComponentProps {
  spec: FlatAssetInstanceSpec;
  beatPulse?: number;
}

/**
 * Shared deterministic motion wrapper for every flat vector asset:
 * applies position (xPct, yPct), scale, rotation, depthLayer, controlled entrance/exit easing,
 * horizontal glide / bob / beat bounce / parade loop — zero arbitrary random motion.
 */
const AssetMotionFrame: React.FC<{
  spec: FlatAssetInstanceSpec;
  beatPulse: number;
  baseWidth: number;
  baseHeight: number;
  children: React.ReactNode;
}> = ({ spec, beatPulse, baseWidth, baseHeight, children }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();
  const t = frame / fps;
  const rawP = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));

  const scaleBase = spec.scale ?? 1.0;
  const rotBase = spec.rotation ?? 0;
  const movement = spec.movement ?? 'FLOAT_BOB';
  const dir = spec.direction ?? 'LTR';
  const entrance = spec.entrance ?? 'POP';
  const exit = spec.exit ?? 'NONE';

  // Controlled entrance (first 14 frames)
  const enterSpring = spring({ frame, fps, config: { damping: 14, stiffness: 180 } });
  const exitFrames = 10;
  const exitP =
    exit === 'NONE'
      ? 1
      : interpolate(
          frame,
          [Math.max(0, durationInFrames - exitFrames), durationInFrames],
          [1, 0],
          { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
        );

  let enterTx = 0;
  let enterTy = 0;
  let enterScale = 1;
  let enterOpacity = 1;

  if (entrance === 'POP') {
    enterScale = interpolate(enterSpring, [0, 1], [0.68, 1]);
    enterOpacity = enterSpring;
  } else if (entrance === 'SLIDE_LEFT') {
    enterTx = interpolate(enterSpring, [0, 1], [width * 0.24, 0]);
    enterOpacity = enterSpring;
  } else if (entrance === 'SLIDE_RIGHT') {
    enterTx = interpolate(enterSpring, [0, 1], [-width * 0.24, 0]);
    enterOpacity = enterSpring;
  } else if (entrance === 'SLIDE_UP') {
    enterTy = interpolate(enterSpring, [0, 1], [height * 0.16, 0]);
    enterOpacity = enterSpring;
  } else if (entrance === 'FADE') {
    enterOpacity = enterSpring;
  }

  let moveTx = 0;
  let moveTy = 0;
  let moveRot = 0;
  let beatScale = 1;

  if (movement === 'GLIDE_HORIZONTAL') {
    const span = width * 1.15;
    const eased = Easing.inOut(Easing.sin)(rawP);
    moveTx = dir === 'RTL' ? interpolate(eased, [0, 1], [span * 0.52, -span * 0.52]) : interpolate(eased, [0, 1], [-span * 0.52, span * 0.52]);
  } else if (movement === 'PARADE_LOOP') {
    const span = width * 1.25;
    const cycle = (t * 0.24) % 1;
    moveTx = dir === 'RTL' ? interpolate(cycle, [0, 1], [span * 0.55, -span * 0.55]) : interpolate(cycle, [0, 1], [-span * 0.55, span * 0.55]);
  } else if (movement === 'FLOAT_BOB') {
    moveTy = Math.sin(t * 2.2) * 10;
  } else if (movement === 'BEAT_BOUNCE') {
    beatScale = 1 + beatPulse * 0.1;
    moveTy = -beatPulse * 10;
  } else if (movement === 'ROTATE_SLOW') {
    moveRot = t * 24 + beatPulse * 10;
  }

  const finalScale = scaleBase * enterScale * beatScale * (exit === 'POP' ? exitP : 1);
  const finalOpacity = Math.max(0, Math.min(1, enterOpacity * (exit === 'FADE' ? exitP : 1)));

  const leftPx = ((spec.xPct ?? 50) / 100) * width - baseWidth / 2;
  const topPx = ((spec.yPct ?? 50) / 100) * height - baseHeight / 2;

  return (
    <div
      style={{
        position: 'absolute',
        left: leftPx,
        top: topPx,
        width: baseWidth,
        height: baseHeight,
        zIndex: (spec.depthLayer ?? 2) * 10,
        opacity: finalOpacity,
        pointerEvents: 'none',
        transform: `translate(${(enterTx + moveTx).toFixed(1)}px, ${(enterTy + moveTy).toFixed(1)}px) scale(${finalScale.toFixed(4)}) rotate(${(rotBase + moveRot).toFixed(2)}deg)`,
        transformOrigin: 'center center',
      }}
    >
      {children}
    </div>
  );
};

// ==================== 1. AnimatedTrain (Original Geometric Light Shuttle Motif) ====================
export const AnimatedTrain: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const wheelSpin = (frame / fps) * 360;
  const primary = spec.color ?? '#FFD84D';
  const secondary = spec.secondaryColor ?? '#2EC4D6';
  const outline = spec.outlineColor ?? '#131D3B';
  const flip = spec.direction === 'RTL' ? -1 : 1;

  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={540} baseHeight={165}>
      <svg width="540" height="165" viewBox="0 0 540 165" style={{ transform: `scaleX(${flip})` }}>
        {/* Rear Coach */}
        <rect x="20" y="34" width="215" height="96" rx="22" fill={primary} stroke={outline} strokeWidth="6" />
        <rect x="20" y="96" width="215" height="16" fill={secondary} />
        {[42, 98, 154].map((wx, i) => (
          <rect key={i} x={wx} y="50" width="42" height="34" rx="8" fill="#FFFFFF" stroke={outline} strokeWidth="4.5" />
        ))}
        {/* Coupler */}
        <rect x="235" y="76" width="24" height="24" rx="4" fill={outline} />
        {/* Aerodynamic Front Shuttle Car (Original Geometric Design) */}
        <path
          d="M258 34 H462 C494 34 522 64 522 104 V118 C522 125 516 130 508 130 H258 Z"
          fill={primary}
          stroke={outline}
          strokeWidth="6"
        />
        <path d="M258 96 H518 V112 H258 Z" fill={secondary} />
        {/* Panoramic Front Cockpit Window */}
        <path
          d="M424 48 H466 C484 48 498 62 502 82 H424 Z"
          fill="#FFFFFF"
          stroke={outline}
          strokeWidth="4.5"
        />
        {[282, 336, 390].map((wx, i) => (
          <rect key={i} x={wx} y="50" width="38" height="32" rx="8" fill="#FFFFFF" stroke={outline} strokeWidth="4.5" />
        ))}
        {/* Headlight glow */}
        <circle cx="510" cy="108" r={8 + beatPulse * 4} fill="#FFFFFF" stroke={outline} strokeWidth="3" />
        {/* Roof Pantograph / Antenna */}
        <path d="M312 34 L334 12 L360 12 L380 34" fill="none" stroke={outline} strokeWidth="5" strokeLinecap="round" />
        {/* Flat Geometric Wheels */}
        {[72, 186, 308, 444].map((cx, i) => (
          <g key={i} transform={`translate(${cx}, 136) rotate(${wheelSpin})`}>
            <circle cx="0" cy="0" r="18" fill={outline} />
            <circle cx="0" cy="0" r="8" fill="#FFFFFF" />
            <line x1="-8" y1="0" x2="8" y2="0" stroke={outline} strokeWidth="3" />
          </g>
        ))}
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 2. TrainStation ====================
export const TrainStation: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const primary = spec.color ?? '#FFFFFF';
  const accent = spec.secondaryColor ?? '#FF5A5F';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={420} baseHeight={230}>
      <svg width="420" height="230" viewBox="0 0 420 230">
        {/* Canopy roof */}
        <path d="M18 82 L60 36 H360 L402 82 Z" fill={accent} stroke={outline} strokeWidth="6" />
        <rect x="38" y="82" width="344" height="18" fill={primary} stroke={outline} strokeWidth="5" />
        {/* Support columns */}
        {[82, 210, 338].map((x, i) => (
          <rect key={i} x={x - 10} y="100" width="20" height="106" fill={primary} stroke={outline} strokeWidth="5" />
        ))}
        {/* Geometric Station Clock */}
        <circle cx="210" cy="58" r="24" fill="#FFFFFF" stroke={outline} strokeWidth="5" />
        <line x1="210" y1="58" x2="210" y2="44" stroke={outline} strokeWidth="4" strokeLinecap="round" />
        <line x1="210" y1="58" x2="222" y2="62" stroke={accent} strokeWidth="4" strokeLinecap="round" />
        {/* Platform base */}
        <rect x="12" y="202" width="396" height="22" rx="6" fill={primary} stroke={outline} strokeWidth="5" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 3. RailwayTrack ====================
export const RailwayTrack: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const frame = useCurrentFrame();
  const primary = spec.color ?? '#131D3B';
  const accent = spec.secondaryColor ?? '#FFD84D';
  const shift = ((frame * 14) % 72) * (spec.direction === 'RTL' ? 1 : -1);
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={1920} baseHeight={54}>
      <svg width="1920" height="54" viewBox="0 0 1920 54">
        <rect x="0" y="10" width="1920" height="10" fill={primary} />
        <rect x="0" y="34" width="1920" height="12" fill={primary} />
        <g transform={`translate(${shift}, 0)`}>
          {Array.from({ length: 32 }).map((_, i) => (
            <rect key={i} x={i * 72 - 72} y="18" width="22" height="18" rx="4" fill={accent} stroke={primary} strokeWidth="3" />
          ))}
        </g>
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 4. CityBuildings ====================
export const CityBuildings: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const c1 = spec.color ?? '#2146C7';
  const c2 = spec.secondaryColor ?? '#FFD84D';
  const outline = spec.outlineColor ?? '#131D3B';
  const blocks = [
    { x: 14, w: 96, h: 170, fill: c1 },
    { x: 118, w: 118, h: 245, fill: '#FFFFFF' },
    { x: 244, w: 88, h: 145, fill: c2 },
    { x: 340, w: 128, h: 270, fill: c1 },
    { x: 476, w: 102, h: 195, fill: '#FFFFFF' },
    { x: 586, w: 112, h: 230, fill: c2 },
    { x: 706, w: 94, h: 160, fill: c1 },
  ];
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={820} baseHeight={300}>
      <svg width="820" height="300" viewBox="0 0 820 300">
        {blocks.map((b, idx) => (
          <g key={idx}>
            <rect
              x={b.x}
              y={290 - b.h}
              width={b.w}
              height={b.h}
              rx="8"
              fill={b.fill}
              stroke={outline}
              strokeWidth="5.5"
            />
            {/* Clean flat geometric window grid */}
            {Array.from({ length: Math.floor((b.h - 36) / 34) }).map((_, r) =>
              [0, 1].map((col) => (
                <rect
                  key={`${r}-${col}`}
                  x={b.x + 18 + col * (b.w / 2 - 14)}
                  y={290 - b.h + 22 + r * 34}
                  width={b.w / 2 - 26}
                  height="18"
                  rx="4"
                  fill={b.fill === '#FFFFFF' ? c1 : '#FFFFFF'}
                  stroke={outline}
                  strokeWidth="3"
                />
              )),
            )}
          </g>
        ))}
        <line x1="0" y1="290" x2="820" y2="290" stroke={outline} strokeWidth="6" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 5. Moon ====================
export const Moon: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const fill = spec.color ?? '#FFD84D';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={160} baseHeight={160}>
      <svg width="160" height="160" viewBox="0 0 160 160">
        <circle cx="80" cy="80" r={64 + beatPulse * 6} fill={fill} opacity="0.22" />
        <path
          d="M92 24 A56 56 0 1 0 134 106 A44 44 0 1 1 92 24 Z"
          fill={fill}
          stroke={outline}
          strokeWidth="5.5"
          strokeLinejoin="round"
        />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 6. Stars ====================
export const Stars: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const fill = spec.color ?? '#FFD84D';
  const alt = spec.secondaryColor ?? '#FFFFFF';
  const pts = [
    { x: 40, y: 36, s: 1.0, c: fill },
    { x: 165, y: 28, s: 0.75, c: alt },
    { x: 270, y: 74, s: 1.15, c: fill },
    { x: 96, y: 112, s: 0.65, c: alt },
    { x: 350, y: 34, s: 0.9, c: fill },
  ];
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={400} baseHeight={145}>
      <svg width="400" height="145" viewBox="0 0 400 145">
        {pts.map((p, i) => {
          const sc = p.s * (1 + beatPulse * (i % 2 === 0 ? 0.28 : 0.14));
          return (
            <g key={i} transform={`translate(${p.x}, ${p.y}) scale(${sc.toFixed(3)})`}>
              <path
                d="M0 -22 L6 -6 L22 0 L6 6 L0 22 L-6 6 L-22 0 L-6 -6 Z"
                fill={p.c}
              />
            </g>
          );
        })}
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 7. Clouds ====================
export const Clouds: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const fill = spec.color ?? '#FFFFFF';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={260} baseHeight={110}>
      <svg width="260" height="110" viewBox="0 0 260 110">
        <path
          d="M44 88 H216 C234 88 246 76 246 60 C246 45 234 34 218 34 C214 16 196 6 176 10 C162 2 138 2 124 14 C106 8 84 18 78 36 C60 36 44 48 44 64 C44 76 34 88 44 88 Z"
          fill={fill}
          stroke={outline}
          strokeWidth="5.5"
          strokeLinejoin="round"
        />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 8. Flowers ====================
export const Flowers: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const petal = spec.color ?? '#FF5A5F';
  const center = spec.secondaryColor ?? '#FFD84D';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={160} baseHeight={160}>
      <svg width="160" height="160" viewBox="0 0 160 160">
        {[0, 60, 120, 180, 240, 300].map((deg) => (
          <ellipse
            key={deg}
            cx="80"
            cy="38"
            rx="22"
            ry="32"
            fill={petal}
            stroke={outline}
            strokeWidth="5"
            transform={`rotate(${deg} 80 80)`}
          />
        ))}
        <circle cx="80" cy="80" r={24 + beatPulse * 4} fill={center} stroke={outline} strokeWidth="5.5" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 9. Smartphone ====================
export const Smartphone: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const body = spec.color ?? '#131D3B';
  const accent = spec.secondaryColor ?? '#5BE3B6';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={150} baseHeight={250}>
      <svg width="150" height="250" viewBox="0 0 150 250">
        <rect x="14" y="10" width="122" height="230" rx="24" fill={body} stroke={outline} strokeWidth="6" />
        <rect x="24" y="28" width="102" height="184" rx="12" fill="#FFFFFF" stroke={outline} strokeWidth="4" />
        <rect x="34" y="44" width="82" height="36" rx="8" fill={accent} stroke={outline} strokeWidth="3.5" />
        <rect x="34" y="92" width="60" height="16" rx="6" fill="#FFD84D" stroke={outline} strokeWidth="3" />
        <rect x="34" y="118" width="82" height="54" rx="10" fill="#7B5CFF" stroke={outline} strokeWidth="3.5" />
        <circle cx="75" cy="224" r="7" fill="#FFFFFF" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 10. Computer ====================
export const Computer: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const frameCol = spec.color ?? '#131D3B';
  const screenAcc = spec.secondaryColor ?? '#2EC4D6';
  const outline = spec.outlineColor ?? '#131D3B';
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={280} baseHeight={210}>
      <svg width="280" height="210" viewBox="0 0 280 210">
        <rect x="24" y="16" width="232" height="142" rx="16" fill={frameCol} stroke={outline} strokeWidth="6" />
        <rect x="38" y="30" width="204" height="114" rx="8" fill="#FFFFFF" stroke={outline} strokeWidth="4" />
        {/* Animated geometric code lines */}
        <rect x="54" y="48" width="96" height="14" rx="5" fill={screenAcc} />
        <rect x="54" y="72" width={128 + beatPulse * 18} height="14" rx="5" fill="#FF5A5F" />
        <rect x="54" y="96" width="144" height="14" rx="5" fill="#FFD84D" />
        <rect x="54" y="120" width="76" height="12" rx="5" fill="#7B5CFF" />
        {/* Laptop base */}
        <path d="M8 164 H272 L254 192 H26 Z" fill={screenAcc} stroke={outline} strokeWidth="6" strokeLinejoin="round" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 11. Vehicles (Original Flat Electric Pod / Scooter) ====================
export const Vehicles: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const body = spec.color ?? '#FF5A5F';
  const accent = spec.secondaryColor ?? '#FFD84D';
  const outline = spec.outlineColor ?? '#131D3B';
  const flip = spec.direction === 'RTL' ? -1 : 1;
  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={220} baseHeight={130}>
      <svg width="220" height="130" viewBox="0 0 220 130" style={{ transform: `scaleX(${flip})` }}>
        <path
          d="M28 84 L54 34 H146 L186 70 V92 H28 Z"
          fill={body}
          stroke={outline}
          strokeWidth="5.5"
          strokeLinejoin="round"
        />
        <path d="M68 44 H136 L160 66 H68 Z" fill="#FFFFFF" stroke={outline} strokeWidth="4.5" />
        <rect x="28" y="76" width="158" height="12" fill={accent} />
        <circle cx="66" cy="98" r="20" fill={outline} />
        <circle cx="66" cy="98" r="9" fill="#FFFFFF" />
        <circle cx="156" cy="98" r="20" fill={outline} />
        <circle cx="156" cy="98" r="9" fill="#FFFFFF" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 12. Characters (Original Flat Geometric Creator Figure) ====================
export const Characters: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const shirt = spec.color ?? '#7B5CFF';
  const accent = spec.secondaryColor ?? '#FFD84D';
  const outline = spec.outlineColor ?? '#131D3B';
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const wave = Math.sin((frame / fps) * 6) * 14;

  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={180} baseHeight={240}>
      <svg width="180" height="240" viewBox="0 0 180 240">
        {/* Legs */}
        <rect x="64" y="162" width="18" height="58" rx="9" fill={outline} />
        <rect x="98" y="162" width="18" height="58" rx="9" fill={outline} />
        {/* Torso */}
        <rect x="52" y="92" width="76" height="82" rx="28" fill={shirt} stroke={outline} strokeWidth="5.5" />
        <circle cx="90" cy="130" r="14" fill={accent} stroke={outline} strokeWidth="4" />
        {/* Waving Geometric Arm */}
        <g transform={`translate(124, 108) rotate(${-35 + wave})`}>
          <rect x="-8" y="-54" width="18" height="62" rx="9" fill={shirt} stroke={outline} strokeWidth="5" />
          <circle cx="1" cy="-58" r="11" fill="#F9CBA7" stroke={outline} strokeWidth="4.5" />
        </g>
        {/* Left Arm */}
        <rect x="34" y="102" width="18" height="58" rx="9" fill={shirt} stroke={outline} strokeWidth="5" />
        {/* Head */}
        <circle cx="90" cy="52" r="34" fill="#F9CBA7" stroke={outline} strokeWidth="5.5" />
        <path d="M56 46 C58 18 122 18 124 46 C108 34 72 34 56 46 Z" fill={outline} />
        {/* Glasses & Joyful Smile */}
        <rect x="66" y="45" width="20" height="14" rx="4" fill="#FFFFFF" stroke={outline} strokeWidth="3.5" />
        <rect x="94" y="45" width="20" height="14" rx="4" fill="#FFFFFF" stroke={outline} strokeWidth="3.5" />
        <path d="M80 68 Q90 78 100 68" fill="none" stroke={outline} strokeWidth="4.5" strokeLinecap="round" />
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 13. DecorativeShapes (Bauhaus Rings, Zigzags, Dots, Sunburst) ====================
export const DecorativeShapes: React.FC<FlatAssetComponentProps> = ({ spec, beatPulse = 0 }) => {
  const c1 = spec.color ?? '#FFD84D';
  const c2 = spec.secondaryColor ?? '#FFFFFF';
  const outline = spec.outlineColor ?? '#131D3B';
  const variant = spec.variant ?? 'RING_BURST';

  return (
    <AssetMotionFrame spec={spec} beatPulse={beatPulse} baseWidth={220} baseHeight={220}>
      <svg width="220" height="220" viewBox="0 0 220 220">
        {variant === 'ZIGZAG' ? (
          <path
            d="M16 140 L54 74 L92 140 L130 74 L168 140 L204 74"
            fill="none"
            stroke={c1}
            strokeWidth="16"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        ) : variant === 'DOT_GRID' ? (
          Array.from({ length: 16 }).map((_, idx) => (
            <circle
              key={idx}
              cx={38 + (idx % 4) * 48}
              cy={38 + Math.floor(idx / 4) * 48}
              r={10 + beatPulse * 3}
              fill={idx % 2 === 0 ? c1 : c2}
            />
          ))
        ) : (
          <g>
            <circle cx="110" cy="110" r={78 + beatPulse * 10} fill="none" stroke={c1} strokeWidth="14" strokeDasharray="28 18" />
            <circle cx="110" cy="110" r="46" fill={c2} stroke={outline} strokeWidth="5" opacity="0.92" />
            <polygon points="110,74 122,102 152,110 122,118 110,146 98,118 68,110 98,102" fill={c1} />
          </g>
        )}
      </svg>
    </AssetMotionFrame>
  );
};

// ==================== 14. AnimatedObjects (Universal Depth-Sorted Dispatcher) ====================
export const AnimatedObjects: React.FC<{
  objects?: FlatAssetInstanceSpec[];
  beatPulse?: number;
}> = ({ objects = [], beatPulse = 0 }) => {
  const sorted = [...objects].sort((a, b) => (a.depthLayer ?? 2) - (b.depthLayer ?? 2));
  return (
    <>
      {sorted.map((obj, idx) => {
        const key = obj.id ?? `${obj.kind}-${idx}`;
        switch (obj.kind) {
          case 'AnimatedTrain':
            return <AnimatedTrain key={key} spec={obj} beatPulse={beatPulse} />;
          case 'TrainStation':
            return <TrainStation key={key} spec={obj} beatPulse={beatPulse} />;
          case 'RailwayTrack':
            return <RailwayTrack key={key} spec={obj} beatPulse={beatPulse} />;
          case 'CityBuildings':
            return <CityBuildings key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Moon':
            return <Moon key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Stars':
            return <Stars key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Clouds':
            return <Clouds key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Flowers':
            return <Flowers key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Smartphone':
            return <Smartphone key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Computer':
            return <Computer key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Vehicles':
            return <Vehicles key={key} spec={obj} beatPulse={beatPulse} />;
          case 'Characters':
            return <Characters key={key} spec={obj} beatPulse={beatPulse} />;
          case 'DecorativeShapes':
          default:
            return <DecorativeShapes key={key} spec={obj} beatPulse={beatPulse} />;
        }
      })}
    </>
  );
};
