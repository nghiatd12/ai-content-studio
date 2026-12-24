import React from 'react';
import { Sequence, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { solveKineticFontSize } from '../flat_vector/KineticTypography';
import type {
  CalloutLabelSpec,
  CauseEffectSpec,
  DiagramOverlaySpec,
  ExplainerPalette,
  ProcessArrowSpec,
  StepBadgeSpec,
  WordCaptionSegmentSpec,
} from './types';

/**
 * 6. ProcessArrow — Animated dashed/curved flow arrow showing cause/process movement.
 */
export const ProcessArrow: React.FC<{
  spec: ProcessArrowSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 14, stiffness: 160 } });

  const x1 = (spec.fromXPct / 100) * width;
  const y1 = (spec.fromYPct / 100) * height;
  const x2 = (spec.toXPct / 100) * width;
  const y2 = (spec.toYPct / 100) * height;
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2 - (spec.curved ? 58 : 0);
  const col = spec.color ?? '#FFD43B';

  const ang = Math.atan2(y2 - my, x2 - mx);
  const headLen = 22;
  const hx1 = x2 - headLen * Math.cos(ang - 0.55);
  const hy1 = y2 - headLen * Math.sin(ang - 0.55);
  const hx2 = x2 - headLen * Math.cos(ang + 0.55);
  const hy2 = y2 - headLen * Math.sin(ang + 0.55);

  const pathD = spec.curved ? `M ${x1} ${y1} Q ${mx} ${my} ${x2} ${y2}` : `M ${x1} ${y1} L ${x2} ${y2}`;

  return (
    <svg
      width={width}
      height={height}
      style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 45, opacity: sp }}
    >
      <path d={pathD} fill="none" stroke={outlineColor} strokeWidth={13} strokeLinecap="round" />
      <path
        d={pathD}
        fill="none"
        stroke={col}
        strokeWidth={7}
        strokeLinecap="round"
        strokeDasharray="18 12"
        strokeDashoffset={-(frame * 2.6)}
      />
      <polygon
        points={`${x2},${y2} ${hx1},${hy1} ${hx2},${hy2}`}
        fill={col}
        stroke={outlineColor}
        strokeWidth={3.5}
        strokeLinejoin="round"
      />
      {spec.label && (
        <text
          x={mx}
          y={my - 14}
          textAnchor="middle"
          fontSize={24}
          fontWeight={800}
          fill="#FFFFFF"
          stroke={outlineColor}
          strokeWidth={6}
          paintOrder="stroke"
        >
          {spec.label}
        </text>
      )}
    </svg>
  );
};

/**
 * 7. CauseEffectConnector — Crisp Cause → Effect two-chip explainer banner.
 */
export const CauseEffectConnector: React.FC<{
  spec: CauseEffectSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const sp = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 14, stiffness: 170 } });
  const topPx = ((spec.yPct ?? 25.5) / 100) * height;
  const accent = spec.accentColor ?? '#FFD43B';

  return (
    <div
      style={{
        position: 'absolute',
        left: Math.round(width * 0.06),
        right: Math.round(width * 0.06),
        top: topPx,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 14,
        opacity: sp,
        transform: `translateY(${interpolate(sp, [0, 1], [18, 0]).toFixed(1)}px)`,
        zIndex: 55,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          padding: '9px 18px',
          borderRadius: 14,
          backgroundColor: '#FFFFFF',
          border: `4px solid ${outlineColor}`,
          color: outlineColor,
          fontSize: 25,
          fontWeight: 800,
          boxShadow: '0 4px 0 rgba(0,0,0,0.28)',
        }}
      >
        {spec.causeLabel}
      </div>
      <div
        style={{
          fontSize: 30,
          fontWeight: 900,
          color: accent,
          WebkitTextStroke: `2px ${outlineColor}`,
        }}
      >
        ➜
      </div>
      <div
        style={{
          padding: '9px 18px',
          borderRadius: 14,
          backgroundColor: accent,
          border: `4px solid ${outlineColor}`,
          color: outlineColor,
          fontSize: 25,
          fontWeight: 800,
          boxShadow: '0 4px 0 rgba(0,0,0,0.28)',
        }}
      >
        {spec.effectLabel}
      </div>
    </div>
  );
};

/**
 * 8. CalloutLabel — Outlined cartoon label pointing to an active surface or cutaway element.
 */
export const CalloutLabel: React.FC<{
  spec: CalloutLabelSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const sp = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 14, stiffness: 185 } });

  const x = (spec.xPct / 100) * width;
  const y = (spec.yPct / 100) * height;

  return (
    <>
      {typeof spec.targetXPct === 'number' && typeof spec.targetYPct === 'number' && (
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 48, opacity: sp }}>
          <line
            x1={x}
            y1={y}
            x2={(spec.targetXPct / 100) * width}
            y2={(spec.targetYPct / 100) * height}
            stroke={outlineColor}
            strokeWidth={5}
            strokeDasharray="8 6"
          />
          <circle
            cx={(spec.targetXPct / 100) * width}
            cy={(spec.targetYPct / 100) * height}
            r={8}
            fill={spec.bgColor ?? '#FFD43B'}
            stroke={outlineColor}
            strokeWidth={3.5}
          />
        </svg>
      )}
      <div
        style={{
          position: 'absolute',
          left: Math.max(24, Math.min(width - 280, x - 110)),
          top: y - 24,
          padding: '8px 16px',
          borderRadius: 14,
          backgroundColor: spec.bgColor ?? '#FFD43B',
          color: spec.textColor ?? outlineColor,
          border: `4px solid ${outlineColor}`,
          fontSize: 24,
          fontWeight: 800,
          whiteSpace: 'nowrap',
          boxShadow: '0 4px 0 rgba(0,0,0,0.28)',
          opacity: sp,
          transform: `scale(${(0.75 + 0.25 * sp).toFixed(3)})`,
          zIndex: 52,
          pointerEvents: 'none',
        }}
      >
        {spec.text}
      </div>
    </>
  );
};

/**
 * 9. StepNumber — Spring-popped numbered step pill in upper safe area.
 */
export const StepNumber: React.FC<{
  spec: StepBadgeSpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 12, stiffness: 190 } });
  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 10,
        padding: '8px 20px',
        borderRadius: 999,
        backgroundColor: '#FFFFFF',
        border: `4px solid ${outlineColor}`,
        boxShadow: '0 5px 0 rgba(0,0,0,0.25)',
        transform: `scale(${(0.7 + 0.3 * sp).toFixed(3)})`,
        opacity: sp,
      }}
    >
      <span
        style={{
          width: 34,
          height: 34,
          borderRadius: '50%',
          backgroundColor: '#FF6B35',
          border: `3px solid ${outlineColor}`,
          color: '#FFFFFF',
          fontSize: 20,
          fontWeight: 900,
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {String(spec.stepNumber).padStart(2, '0')}
      </span>
      <span style={{ fontSize: 22, fontWeight: 800, color: outlineColor, letterSpacing: '0.04em' }}>
        {spec.stepLabel}
      </span>
    </div>
  );
};

/**
 * 10. KineticTitle — Bold outlined upper-sky Vietnamese heading (auto-wrapped, ZERO clipping).
 */
export const KineticTitle: React.FC<{
  title: string;
  stepBadge?: StepBadgeSpec | null;
  palette: ExplainerPalette;
  titleColor?: string;
}> = ({ title, stepBadge, palette, titleColor }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const sp = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 14, stiffness: 165 } });
  const safeX = Math.round(width * 0.075);
  const boxW = width - safeX * 2;
  const fontSize = solveKineticFontSize(title, boxW, height * 0.14, 2, 42, 74);
  const fillCol = titleColor ?? palette.accentTitle;

  return (
    <div
      style={{
        position: 'absolute',
        left: safeX,
        top: Math.round(height * 0.1),
        width: boxW,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 14,
        textAlign: 'center',
        zIndex: 60,
        pointerEvents: 'none',
      }}
    >
      {stepBadge && <StepNumber spec={stepBadge} outlineColor={palette.outline} />}
      <div
        style={{
          fontSize,
          lineHeight: 1.16,
          fontWeight: 900,
          color: fillCol,
          WebkitTextStroke: `4px ${palette.outline}`,
          paintOrder: 'stroke fill',
          textShadow: '0 6px 0 rgba(0, 0, 0, 0.34)',
          transform: `translateY(${interpolate(sp, [0, 1], [24, 0]).toFixed(1)}px) scale(${(0.9 + 0.1 * sp).toFixed(3)})`,
          opacity: sp,
        }}
      >
        {title}
      </div>
    </div>
  );
};

/**
 * 11. WordHighlightCaption — Reference A signature caption: crisp white Vietnamese text with thick dark outline
 * and word-by-word golden yellow highlight pinned cleanly in the lower cutaway zone.
 */
const SingleCaptionPhrase: React.FC<{
  seg: WordCaptionSegmentSpec;
  outlineColor: string;
  highlightColor: string;
}> = ({ seg, outlineColor, highlightColor }) => {
  const frame = useCurrentFrame();
  const { width, durationInFrames } = useVideoConfig();
  const words = seg.text.trim().split(/\s+/).filter(Boolean);
  const p = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const activeIdx = Math.min(words.length - 1, Math.floor(p * words.length));
  const safeX = Math.round(width * 0.08);
  const fontSize = solveKineticFontSize(seg.text, width - safeX * 2, 130, 2, 40, 56);

  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        justifyContent: 'center',
        columnGap: Math.round(fontSize * 0.28),
        rowGap: 8,
        width: '100%',
        textAlign: 'center',
      }}
    >
      {words.map((w, i) => {
        const isCurrent = i === activeIdx;
        const isSpoken = i <= activeIdx;
        return (
          <span
            key={i}
            style={{
              fontSize,
              lineHeight: 1.24,
              fontWeight: 900,
              color: isCurrent ? highlightColor : isSpoken ? '#FFFFFF' : '#F1F5F9',
              WebkitTextStroke: `5px ${outlineColor}`,
              paintOrder: 'stroke fill',
              textShadow: '0 5px 10px rgba(0,0,0,0.55)',
              transform: isCurrent ? 'scale(1.07)' : 'scale(1)',
              display: 'inline-block',
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

export const WordHighlightCaption: React.FC<{
  segments?: WordCaptionSegmentSpec[];
  fallbackText?: string;
  palette: ExplainerPalette;
}> = ({ segments, fallbackText, palette }) => {
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const list: WordCaptionSegmentSpec[] =
    segments && segments.length > 0 ? segments : fallbackText ? [{ text: fallbackText }] : [];
  if (list.length === 0) return null;

  const sliceFrames = Math.max(15, Math.floor(durationInFrames / list.length));
  const safeX = Math.round(width * 0.075);

  return (
    <div
      style={{
        position: 'absolute',
        left: safeX,
        width: width - safeX * 2,
        top: Math.round(height * 0.75),
        zIndex: 75,
        pointerEvents: 'none',
      }}
    >
      {list.map((seg, idx) => {
        const fromF =
          typeof seg.start_sec === 'number' && typeof seg.end_sec === 'number' && seg.end_sec > seg.start_sec
            ? Math.min(durationInFrames - 12, Math.max(0, Math.round(seg.start_sec * fps)))
            : idx * sliceFrames;
        const durF =
          typeof seg.start_sec === 'number' && typeof seg.end_sec === 'number' && seg.end_sec > seg.start_sec
            ? Math.max(12, Math.min(durationInFrames - fromF, Math.round((seg.end_sec - seg.start_sec) * fps)))
            : idx === list.length - 1
              ? Math.max(12, durationInFrames - fromF)
              : sliceFrames;

        return (
          <Sequence key={`${idx}-${fromF}`} from={fromF} durationInFrames={durF} layout="none">
            <SingleCaptionPhrase
              seg={seg}
              outlineColor={palette.outline}
              highlightColor={palette.accentHighlight}
            />
          </Sequence>
        );
      })}
    </div>
  );
};

/**
 * 12. DiagramOverlay — Compact animated efficiency / water-clarity / energy gauge card.
 */
export const DiagramOverlay: React.FC<{
  spec: DiagramOverlaySpec;
  outlineColor?: string;
}> = ({ spec, outlineColor = '#1D1E26' }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const sp = spring({ frame: Math.max(0, frame - 10), fps, config: { damping: 14, stiffness: 150 } });
  const isIllustrative = (spec.dataKind ?? 'ILLUSTRATIVE') === 'ILLUSTRATIVE';
  const hasBar = typeof spec.progressPct === 'number';
  const barW = hasBar ? Math.max(4, Math.min(100, (spec.progressPct ?? 0) * sp)) : 0;

  return (
    <div
      style={{
        position: 'absolute',
        left: Math.round(((spec.xPct ?? 50) / 100) * width - 260),
        top: Math.round(((spec.yPct ?? 83.5) / 100) * height),
        width: 520,
        padding: '14px 20px',
        borderRadius: 16,
        backgroundColor: 'rgba(255, 255, 255, 0.96)',
        border: `4px solid ${outlineColor}`,
        boxShadow: '0 6px 0 rgba(0,0,0,0.26)',
        opacity: sp,
        transform: `scale(${(0.84 + 0.16 * sp).toFixed(3)})`,
        zIndex: 56,
        pointerEvents: 'none',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <span style={{ fontSize: 18, fontWeight: 800, color: '#475569', textTransform: 'uppercase' }}>
          {spec.title}
        </span>
        <span
          style={{
            fontSize: 14,
            fontWeight: 800,
            padding: '2px 10px',
            borderRadius: 99,
            backgroundColor: isIllustrative ? '#FEF3C7' : '#DCFCE7',
            color: isIllustrative ? '#92400E' : '#166534',
            border: `2px solid ${outlineColor}`,
          }}
        >
          {isIllustrative ? 'MINH HỌA (ILLUSTRATIVE)' : 'ĐÃ KIỂM CHỨNG'}
        </span>
      </div>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 6, gap: 10 }}>
        <span style={{ fontSize: 22, fontWeight: 800, color: outlineColor }}>{spec.metricLabel}</span>
        <span style={{ fontSize: 25, fontWeight: 900, color: spec.statusColor ?? '#16A34A' }}>{spec.metricValue}</span>
      </div>
      {hasBar && (
        <div
          style={{
            marginTop: 8,
            height: 12,
            borderRadius: 99,
            backgroundColor: '#E2E8F0',
            border: `2.5px solid ${outlineColor}`,
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${barW.toFixed(1)}%`,
              height: '100%',
              backgroundColor: spec.statusColor ?? '#22C55E',
            }}
          />
        </div>
      )}
      {spec.dataSourceNote && (
        <div style={{ marginTop: 6, fontSize: 15, fontWeight: 600, color: '#64748B' }}>
          Nguồn: {spec.dataSourceNote}
        </div>
      )}
    </div>
  );
};
