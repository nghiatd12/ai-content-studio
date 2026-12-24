import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type { FlatColorPalette, KineticTypoStyle } from './types';

/**
 * Dynamic Vietnamese kinetic font-size solver ensuring ZERO horizontal/vertical clipping
 * while allowing bold lyrics to occupy 30–65% of the composition cleanly.
 */
export function solveKineticFontSize(
  text: string,
  boxWidthPx: number,
  boxHeightPx: number,
  targetLines = 2,
  minPx = 36,
  maxPx = 128,
): number {
  const clean = text.trim();
  if (!clean) return minPx;
  const words = clean.split(/\s+/);
  const longestWord = Math.max(...words.map((w) => w.length), 1);

  const byHeight = (boxHeightPx / Math.max(1, targetLines)) * 0.72;
  const byLongestWord = (boxWidthPx * 0.9) / (longestWord * 0.66);
  const totalCharsPerLine = Math.max(8, clean.length / Math.max(1, targetLines));
  const byLineWidth = (boxWidthPx * 0.92) / (totalCharsPerLine * 0.58);

  const chosen = Math.min(maxPx, byHeight, byLongestWord, byLineWidth);
  return Math.max(minPx, Math.round(chosen));
}

export interface KineticBaseProps {
  text: string;
  palette: FlatColorPalette;
  fontSize: number;
  highlightWords?: string[];
  align?: 'left' | 'center' | 'right';
  beatPulse?: number;
  progress01?: number;
  wordsWithTiming?: Array<{ word: string; start_sec: number; end_sec: number }>;
  currentGlobalSec?: number;
}

function isWordHighlighted(word: string, highlightWords?: string[]): boolean {
  if (!highlightWords?.length) return false;
  const clean = word.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
  if (!clean) return false;
  return highlightWords.some((hw) => {
    const h = hw.toLowerCase();
    return h === clean || (clean.length >= 2 && h.split(/\s+/).includes(clean));
  });
}

const baseWrapStyle = (fontSize: number, align: 'left' | 'center' | 'right'): React.CSSProperties => ({
  display: 'flex',
  flexWrap: 'wrap',
  justifyContent: align === 'left' ? 'flex-start' : align === 'right' ? 'flex-end' : 'center',
  columnGap: Math.round(fontSize * 0.28),
  rowGap: Math.round(fontSize * 0.14),
  lineHeight: 1.18,
  paddingTop: 10,
  paddingBottom: 10,
  fontWeight: 800,
  fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
  textAlign: align,
  width: '100%',
});

// ==================== 1. WordReveal ====================
export const WordReveal: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.trim().split(/\s+/).filter(Boolean);
  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, i) => {
        const sp = spring({ frame: Math.max(0, frame - i * 4), fps, config: { damping: 14, stiffness: 180 } });
        const hi = isWordHighlighted(w, highlightWords);
        return (
          <span
            key={i}
            style={{
              fontSize,
              color: hi ? palette.accent : palette.text,
              opacity: sp,
              transform: `translateY(${interpolate(sp, [0, 1], [34, 0]).toFixed(1)}px)`,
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

// ==================== 2. CharacterReveal (Word-grouped so Vietnamese clusters never split!) ====================
export const CharacterReveal: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.trim().split(/\s+/).filter(Boolean);
  let charCursor = 0;
  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, wi) => {
        const hi = isWordHighlighted(w, highlightWords);
        const chars = Array.from(w.normalize('NFC'));
        return (
          <span key={wi} style={{ display: 'inline-flex', whiteSpace: 'nowrap' }}>
            {chars.map((ch, ci) => {
              const idx = charCursor++;
              const sp = spring({ frame: Math.max(0, frame - idx * 1.4), fps, config: { damping: 16, stiffness: 210 } });
              return (
                <span
                  key={ci}
                  style={{
                    fontSize,
                    color: hi ? palette.accent : palette.text,
                    opacity: sp,
                    transform: `translateY(${interpolate(sp, [0, 1], [22, 0]).toFixed(1)}px)`,
                    display: 'inline-block',
                  }}
                >
                  {ch}
                </span>
              );
            })}
          </span>
        );
      })}
    </div>
  );
};

// ==================== 3. LineReveal ====================
export const LineReveal: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  align = 'center',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 16, stiffness: 140 } });
  const clipRight = interpolate(sp, [0, 1], [100, 0]);
  return (
    <div style={{ width: '100%', overflow: 'hidden', paddingTop: 10, paddingBottom: 10 }}>
      <div
        style={{
          fontSize,
          lineHeight: 1.2,
          fontWeight: 800,
          color: palette.text,
          textAlign: align,
          clipPath: `inset(0 ${clipRight.toFixed(1)}% 0 0)`,
        }}
      >
        {text}
      </div>
    </div>
  );
};

// ==================== 4. ScaleIn ====================
export const ScaleIn: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
  beatPulse = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 13, stiffness: 190 } });
  const sc = interpolate(sp, [0, 1], [0.55, 1]) * (1 + beatPulse * 0.045);
  return (
    <div style={{ ...baseWrapStyle(fontSize, align), transform: `scale(${sc.toFixed(4)})`, opacity: sp }}>
      {text.trim().split(/\s+/).map((w, i) => (
        <span key={i} style={{ fontSize, color: isWordHighlighted(w, highlightWords) ? palette.accent : palette.text }}>
          {w}
        </span>
      ))}
    </div>
  );
};

// ==================== 5. SlideIn ====================
export const SlideIn: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'left',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 15, stiffness: 150 } });
  const tx = interpolate(sp, [0, 1], [align === 'right' ? 90 : -90, 0]);
  return (
    <div style={{ ...baseWrapStyle(fontSize, align), transform: `translateX(${tx.toFixed(1)}px)`, opacity: sp }}>
      {text.trim().split(/\s+/).map((w, i) => (
        <span key={i} style={{ fontSize, color: isWordHighlighted(w, highlightWords) ? palette.accent : palette.text }}>
          {w}
        </span>
      ))}
    </div>
  );
};

// ==================== 6. RotateIn ====================
export const RotateIn: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 13, stiffness: 165 } });
  const rot = interpolate(sp, [0, 1], [-8, 0]);
  const sc = interpolate(sp, [0, 1], [0.85, 1]);
  return (
    <div
      style={{
        ...baseWrapStyle(fontSize, align),
        transform: `rotate(${rot.toFixed(2)}deg) scale(${sc.toFixed(4)})`,
        opacity: sp,
      }}
    >
      {text.trim().split(/\s+/).map((w, i) => (
        <span key={i} style={{ fontSize, color: isWordHighlighted(w, highlightWords) ? palette.accent : palette.text }}>
          {w}
        </span>
      ))}
    </div>
  );
};

// ==================== 7. PopAnimation ====================
export const PopAnimation: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
  beatPulse = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.trim().split(/\s+/).filter(Boolean);
  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, i) => {
        const sp = spring({ frame: Math.max(0, frame - i * 3), fps, config: { damping: 10, stiffness: 220 } });
        const hi = isWordHighlighted(w, highlightWords);
        const sc = interpolate(sp, [0, 1], [0.25, 1]) * (hi ? 1 + beatPulse * 0.08 : 1);
        return (
          <span
            key={i}
            style={{
              fontSize,
              color: hi ? palette.bg : palette.text,
              backgroundColor: hi ? palette.accent : 'transparent',
              padding: hi ? '4px 18px' : 0,
              borderRadius: hi ? 16 : 0,
              transform: `scale(${sc.toFixed(4)})`,
              opacity: sp,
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

// ==================== 8. TextHighlight ====================
export const TextHighlight: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  highlightWords,
  align = 'center',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.trim().split(/\s+/).filter(Boolean);
  const swipe = Easing.out(Easing.cubic)(Math.min(1, frame / Math.max(1, fps * 0.45)));
  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, i) => {
        const hi = isWordHighlighted(w, highlightWords);
        return (
          <span
            key={i}
            style={{
              position: 'relative',
              display: 'inline-block',
              fontSize,
              color: hi ? palette.outline : palette.text,
              padding: hi ? '4px 16px' : '4px 2px',
            }}
          >
            {hi && (
              <span
                style={{
                  position: 'absolute',
                  inset: 0,
                  borderRadius: 14,
                  backgroundColor: palette.accent,
                  border: `3px solid ${palette.outline}`,
                  transform: `scaleX(${swipe.toFixed(3)})`,
                  transformOrigin: 'left center',
                  zIndex: -1,
                }}
              />
            )}
            {w}
          </span>
        );
      })}
    </div>
  );
};

// ==================== 9. KaraokeText ====================
export const KaraokeText: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  align = 'center',
  progress01 = 0.5,
  wordsWithTiming,
  currentGlobalSec = 0,
}) => {
  const words = text.trim().split(/\s+/).filter(Boolean);
  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, i) => {
        let filled = false;
        if (wordsWithTiming && wordsWithTiming[i]) {
          filled = currentGlobalSec >= wordsWithTiming[i].start_sec;
        } else {
          filled = progress01 >= i / Math.max(1, words.length);
        }
        return (
          <span
            key={i}
            style={{
              fontSize,
              color: filled ? palette.accent : palette.text,
              opacity: filled ? 1 : 0.45,
              display: 'inline-block',
              transition: 'none',
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

// ==================== 10. WordByWordHighlight ====================
export const WordByWordHighlight: React.FC<KineticBaseProps> = ({
  text,
  palette,
  fontSize,
  align = 'center',
  beatPulse = 0,
  progress01 = 0.5,
  wordsWithTiming,
  currentGlobalSec = 0,
}) => {
  const words = text.trim().split(/\s+/).filter(Boolean);
  let activeIdx = Math.min(words.length - 1, Math.floor(progress01 * words.length));
  if (wordsWithTiming && wordsWithTiming.length > 0) {
    const found = wordsWithTiming.findIndex(
      (wt) => currentGlobalSec >= wt.start_sec && currentGlobalSec <= wt.end_sec + 0.12,
    );
    if (found >= 0) activeIdx = found;
  }

  return (
    <div style={baseWrapStyle(fontSize, align)}>
      {words.map((w, i) => {
        const isActive = i === activeIdx;
        const isPast = i < activeIdx;
        return (
          <span
            key={i}
            style={{
              fontSize,
              color: isActive ? palette.outline : isPast ? palette.text : palette.text,
              backgroundColor: isActive ? palette.accent : 'transparent',
              border: isActive ? `3px solid ${palette.outline}` : '3px solid transparent',
              borderRadius: 16,
              padding: '2px 14px',
              opacity: isActive ? 1 : isPast ? 0.92 : 0.45,
              transform: isActive ? `scale(${(1.06 + beatPulse * 0.05).toFixed(3)})` : 'scale(1)',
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

// ==================== 11. DynamicTextComposition (Master Dispatcher) ====================
export const DynamicTextComposition: React.FC<
  KineticBaseProps & {
    styleKind?: KineticTypoStyle;
    secondaryText?: string;
    sectionBadge?: string;
  }
> = ({
  styleKind = 'WordByWordHighlight',
  secondaryText,
  sectionBadge,
  palette,
  fontSize,
  align = 'center',
  ...rest
}) => {
  const renderMain = () => {
    const p = { ...rest, palette, fontSize, align };
    switch (styleKind) {
      case 'WordReveal':
        return <WordReveal {...p} />;
      case 'CharacterReveal':
        return <CharacterReveal {...p} />;
      case 'LineReveal':
        return <LineReveal {...p} />;
      case 'ScaleIn':
        return <ScaleIn {...p} />;
      case 'SlideIn':
        return <SlideIn {...p} />;
      case 'RotateIn':
        return <RotateIn {...p} />;
      case 'PopAnimation':
        return <PopAnimation {...p} />;
      case 'TextHighlight':
        return <TextHighlight {...p} />;
      case 'KaraokeText':
        return <KaraokeText {...p} />;
      case 'WordByWordHighlight':
      case 'DynamicTextComposition':
      default:
        return <WordByWordHighlight {...p} />;
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: align === 'left' ? 'flex-start' : align === 'right' ? 'flex-end' : 'center',
        gap: 14,
        width: '100%',
      }}
    >
      {sectionBadge && (
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            padding: '7px 18px',
            borderRadius: 999,
            backgroundColor: palette.accent,
            color: palette.outline,
            border: `3px solid ${palette.outline}`,
            fontSize: Math.max(18, Math.round(fontSize * 0.3)),
            fontWeight: 800,
            letterSpacing: '0.06em',
            textTransform: 'uppercase',
          }}
        >
          {sectionBadge}
        </div>
      )}
      {renderMain()}
      {secondaryText && (
        <div
          style={{
            fontSize: Math.max(22, Math.round(fontSize * 0.42)),
            lineHeight: 1.32,
            fontWeight: 700,
            color: palette.text,
            opacity: 0.88,
            textAlign: align,
            maxWidth: '94%',
          }}
        >
          {secondaryText}
        </div>
      )}
    </div>
  );
};
