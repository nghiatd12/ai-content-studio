import React from 'react';
import { AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig } from 'remotion';
import type { MotionMusicSyncSpec } from '../types';
import { AnimatedObjects } from './FlatVectorAssets';
import { GraphicTransition } from './GraphicTransitions';
import { DynamicTextComposition, solveKineticFontSize } from './KineticTypography';
import {
  FLAT_COLOR_PALETTES,
  type FlatColorKey,
  type FlatColorPalette,
  type FlatLyricLineItem,
  type FlatSceneLayoutKind,
  type FlatVectorSceneSpec,
} from './types';

function resolvePalette(key?: FlatColorKey): FlatColorPalette {
  if (key && FLAT_COLOR_PALETTES[key]) return FLAT_COLOR_PALETTES[key];
  return FLAT_COLOR_PALETTES.ROYAL_BLUE;
}

/**
 * Clean flat-vector background graphic layer (zero heavy 3D, ultra-fast on Intel UHD 730).
 */
const FlatGraphicBackdrop: React.FC<{
  layout: FlatSceneLayoutKind;
  palette: FlatColorPalette;
  splitPalette: FlatColorPalette;
  isPortrait: boolean;
  beatPulse: number;
  energyLevel: 'CALM' | 'MEDIUM' | 'HIGH';
}> = ({ layout, palette, splitPalette, isPortrait, beatPulse, energyLevel }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;

  if (layout === 'SPLIT_COMPOSITION') {
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        {isPortrait ? (
          <>
            <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: '50%', backgroundColor: palette.bg }} />
            <div
              style={{
                position: 'absolute',
                bottom: 0,
                left: 0,
                right: 0,
                height: '50%',
                backgroundColor: splitPalette.bg,
                borderTop: `8px solid ${palette.outline}`,
              }}
            />
          </>
        ) : (
          <>
            <div style={{ position: 'absolute', top: 0, bottom: 0, left: 0, width: '50%', backgroundColor: palette.bg }} />
            <div
              style={{
                position: 'absolute',
                top: 0,
                bottom: 0,
                right: 0,
                width: '50%',
                backgroundColor: splitPalette.bg,
                borderLeft: `8px solid ${palette.outline}`,
              }}
            />
          </>
        )}
      </AbsoluteFill>
    );
  }

  if (layout === 'CHORUS_HIGHLIGHT') {
    const rot = (t * 14) % 360;
    const rays = 16;
    const cx = width / 2;
    const cy = height / 2;
    const rad = Math.max(width, height) * 1.1;
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none', overflow: 'hidden' }}>
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
          <g transform={`translate(${cx}, ${cy}) rotate(${rot.toFixed(2)}) scale(${(1 + beatPulse * 0.04).toFixed(3)})`}>
            {Array.from({ length: rays }).map((_, idx) => {
              const a1 = ((idx * 2) / (rays * 2)) * Math.PI * 2;
              const a2 = ((idx * 2 + 1) / (rays * 2)) * Math.PI * 2;
              const x1 = Math.cos(a1) * rad;
              const y1 = Math.sin(a1) * rad;
              const x2 = Math.cos(a2) * rad;
              const y2 = Math.sin(a2) * rad;
              return (
                <polygon
                  key={idx}
                  points={`0,0 ${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`}
                  fill={palette.bgSecondary}
                  opacity={0.48}
                />
              );
            })}
          </g>
        </svg>
      </AbsoluteFill>
    );
  }

  if (layout === 'REPEATING_MOTIF_PARADE') {
    const stripeShift = (frame * 3) % 120;
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none', overflow: 'hidden' }}>
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: isPortrait ? '54%' : '56%',
            height: isPortrait ? '28%' : '30%',
            backgroundColor: palette.bgSecondary,
            borderTop: `6px solid ${palette.outline}`,
            borderBottom: `6px solid ${palette.outline}`,
          }}
        />
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, opacity: 0.22 }}>
          {Array.from({ length: 20 }).map((_, idx) => (
            <rect
              key={idx}
              x={idx * 120 - stripeShift}
              y={isPortrait ? height * 0.56 : height * 0.58}
              width={48}
              height={isPortrait ? height * 0.24 : height * 0.26}
              fill={palette.accent}
            />
          ))}
        </svg>
      </AbsoluteFill>
    );
  }

  if (layout === 'HORIZONTAL_JOURNEY') {
    const groundTop = isPortrait ? '60%' : '62%';
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none' }}>
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: groundTop,
            bottom: 0,
            backgroundColor: palette.bgSecondary,
            borderTop: `6px solid ${palette.outline}`,
          }}
        />
      </AbsoluteFill>
    );
  }

  if (layout === 'FULL_KINETIC_WORDS' || layout === 'MULTI_OBJECT_COLLAGE') {
    const cols = isPortrait ? 6 : 10;
    const rows = isPortrait ? 10 : 6;
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none', overflow: 'hidden' }}>
        <svg width={width} height={height} style={{ opacity: energyLevel === 'HIGH' ? 0.22 : 0.14 }}>
          {Array.from({ length: cols * rows }).map((_, idx) => {
            const c = idx % cols;
            const r = Math.floor(idx / cols);
            return (
              <circle
                key={idx}
                cx={((c + 0.5) / cols) * width}
                cy={((r + 0.5) / rows) * height}
                r={5 + beatPulse * 3}
                fill={palette.accent}
              />
            );
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  if (layout === 'LARGE_TYPO_SMALL_ILLUS') {
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none', overflow: 'hidden' }}>
        <div
          style={{
            position: 'absolute',
            ...(isPortrait
              ? { bottom: 0, left: 0, right: 0, height: '42%', borderTop: `6px solid ${palette.outline}` }
              : { right: 0, top: 0, bottom: 0, width: '40%', borderLeft: `6px solid ${palette.outline}` }),
            backgroundColor: palette.bgSecondary,
          }}
        />
      </AbsoluteFill>
    );
  }

  if (layout === 'CENTER_HERO_OBJECT') {
    const ringSize = Math.round(Math.min(width, height) * (isPortrait ? 0.62 : 0.66));
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none', alignItems: 'center', justifyContent: 'center' }}>
        <div
          style={{
            width: ringSize,
            height: ringSize,
            borderRadius: '50%',
            backgroundColor: palette.bgSecondary,
            border: `8px solid ${palette.outline}`,
            transform: `scale(${(1 + beatPulse * 0.04).toFixed(3)})`,
          }}
        />
      </AbsoluteFill>
    );
  }

  // MINIMALIST_LYRIC
  return (
    <AbsoluteFill style={{ backgroundColor: palette.bg, pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute',
          inset: isPortrait ? 38 : 42,
          border: `4px solid ${palette.bgSecondary}`,
          borderRadius: 28,
        }}
      />
    </AbsoluteFill>
  );
};

/**
 * Compute adaptive typography container box (width, height, position, alignment, targetLines)
 * independently for Horizontal (1920x1080) and Vertical (1080x1920) — NEVER cropping!
 */
function getAdaptiveTypoBox(
  layout: FlatSceneLayoutKind,
  width: number,
  height: number,
  isPortrait: boolean,
  textAreaPct: number,
): {
  left: number;
  top: number;
  boxWidth: number;
  boxHeight: number;
  align: 'left' | 'center' | 'right';
  targetLines: number;
  maxFontPx: number;
} {
  const clampedPct = Math.max(30, Math.min(65, textAreaPct || 46));
  const safeX = Math.round(width * (isPortrait ? 0.08 : 0.065));
  const safeTop = Math.round(height * (isPortrait ? 0.11 : 0.08));
  const safeBottom = Math.round(height * (isPortrait ? 0.14 : 0.09));
  const innerW = width - safeX * 2;
  const innerH = height - safeTop - safeBottom;

  switch (layout) {
    case 'LARGE_TYPO_SMALL_ILLUS':
      if (isPortrait) {
        return {
          left: safeX,
          top: safeTop,
          boxWidth: innerW,
          boxHeight: Math.round(innerH * 0.48),
          align: 'left',
          targetLines: 3,
          maxFontPx: 108,
        };
      }
      return {
        left: safeX,
        top: Math.round(height * 0.18),
        boxWidth: Math.round(width * 0.5),
        boxHeight: Math.round(height * 0.64),
        align: 'left',
        targetLines: 3,
        maxFontPx: 112,
      };

    case 'SPLIT_COMPOSITION':
      if (isPortrait) {
        return {
          left: safeX,
          top: safeTop,
          boxWidth: innerW,
          boxHeight: Math.round(height * 0.36),
          align: 'center',
          targetLines: 3,
          maxFontPx: 96,
        };
      }
      return {
        left: safeX,
        top: Math.round(height * 0.16),
        boxWidth: Math.round(width * 0.4),
        boxHeight: Math.round(height * 0.68),
        align: 'left',
        targetLines: 3,
        maxFontPx: 98,
      };

    case 'HORIZONTAL_JOURNEY':
    case 'REPEATING_MOTIF_PARADE':
      return {
        left: safeX,
        top: safeTop,
        boxWidth: innerW,
        boxHeight: Math.round(height * (isPortrait ? 0.38 : 0.42)),
        align: 'center',
        targetLines: 2,
        maxFontPx: isPortrait ? 94 : 108,
      };

    case 'CENTER_HERO_OBJECT':
      return {
        left: safeX,
        top: safeTop,
        boxWidth: innerW,
        boxHeight: Math.round(height * (isPortrait ? 0.28 : 0.28)),
        align: 'center',
        targetLines: 2,
        maxFontPx: isPortrait ? 86 : 94,
      };

    case 'FULL_KINETIC_WORDS':
    case 'CHORUS_HIGHLIGHT':
      return {
        left: safeX,
        top: Math.round(height * (isPortrait ? 0.2 : 0.16)),
        boxWidth: innerW,
        boxHeight: Math.round(height * (clampedPct / 100)),
        align: 'center',
        targetLines: isPortrait ? 3 : 2,
        maxFontPx: isPortrait ? 118 : 132,
      };

    case 'MULTI_OBJECT_COLLAGE':
      return {
        left: safeX,
        top: Math.round(height * (isPortrait ? 0.3 : 0.28)),
        boxWidth: innerW,
        boxHeight: Math.round(height * (isPortrait ? 0.36 : 0.42)),
        align: 'center',
        targetLines: 2,
        maxFontPx: isPortrait ? 92 : 104,
      };

    case 'MINIMALIST_LYRIC':
    default:
      return {
        left: safeX,
        top: Math.round(height * (isPortrait ? 0.28 : 0.24)),
        boxWidth: innerW,
        boxHeight: Math.round(height * (isPortrait ? 0.42 : 0.5)),
        align: 'center',
        targetLines: isPortrait ? 3 : 2,
        maxFontPx: isPortrait ? 102 : 116,
      };
  }
}

/**
 * Beat-reactive minimal flat equalizer bar pinned safely at the bottom edge for music energy.
 */
const FlatBeatStrip: React.FC<{
  palette: FlatColorPalette;
  beatPulse: number;
  isPortrait: boolean;
}> = ({ palette, beatPulse, isPortrait }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const bars = isPortrait ? 14 : 24;
  const bottomOffset = isPortrait ? Math.round(height * 0.045) : Math.round(height * 0.04);
  const stripWidth = Math.round(width * (isPortrait ? 0.62 : 0.38));

  return (
    <div
      style={{
        position: 'absolute',
        left: (width - stripWidth) / 2,
        bottom: bottomOffset,
        width: stripWidth,
        height: 28,
        display: 'flex',
        alignItems: 'flex-end',
        justifyContent: 'space-between',
        gap: 6,
        zIndex: 80,
        pointerEvents: 'none',
      }}
    >
      {Array.from({ length: bars }).map((_, idx) => {
        const wave = Math.abs(Math.sin(frame * 0.16 + idx * 0.65));
        const h = Math.round(6 + (wave * 12 + beatPulse * 12));
        return (
          <div
            key={idx}
            style={{
              flex: 1,
              height: Math.min(28, h),
              borderRadius: 99,
              backgroundColor: idx % 3 === 0 ? palette.accent : palette.text,
              opacity: 0.72,
            }}
          />
        );
      })}
    </div>
  );
};

interface ResolvedLyricSlice {
  text: string;
  fromLocalFrame: number;
  durationInFrames: number;
  startGlobalSec: number;
  endGlobalSec: number;
  highlightWords?: string[];
  words?: Array<{ word: string; start_sec: number; end_sec: number }>;
}

const SingleLyricBeatSlide: React.FC<{
  slice: ResolvedLyricSlice;
  spec: FlatVectorSceneSpec;
  palette: FlatColorPalette;
  box: ReturnType<typeof getAdaptiveTypoBox>;
  beatPulse: number;
  globalStartSec: number;
  isFirstSlice: boolean;
}> = ({ slice, spec, palette, box, beatPulse, globalStartSec, isFirstSlice }) => {
  const localSlideFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress01 = Math.min(1, Math.max(0, localSlideFrame / Math.max(1, slice.durationInFrames - 1)));
  const currentGlobalSec = slice.startGlobalSec + localSlideFrame / fps;

  const fontSize = solveKineticFontSize(
    slice.text,
    box.boxWidth,
    box.boxHeight * (spec.secondaryText && isFirstSlice ? 0.72 : 0.86),
    box.targetLines,
    42,
    box.maxFontPx,
  );

  return (
    <div
      style={{
        position: 'absolute',
        left: box.left,
        top: box.top,
        width: box.boxWidth,
        height: box.boxHeight,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: box.align === 'left' ? 'flex-start' : box.align === 'right' ? 'flex-end' : 'center',
        zIndex: 60,
        pointerEvents: 'none',
      }}
    >
      <DynamicTextComposition
        text={slice.text}
        styleKind={spec.typographyStyle ?? 'WordByWordHighlight'}
        palette={palette}
        fontSize={fontSize}
        align={box.align}
        highlightWords={slice.highlightWords ?? spec.highlightWords}
        beatPulse={beatPulse}
        progress01={progress01}
        wordsWithTiming={slice.words}
        currentGlobalSec={currentGlobalSec || globalStartSec}
        sectionBadge={spec.sectionBadge}
        secondaryText={isFirstSlice ? spec.secondaryText : undefined}
      />
    </div>
  );
};

export const FlatVectorSceneStage: React.FC<{
  spec: FlatVectorSceneSpec;
  fallbackTitle: string;
  sceneStartSec: number;
  beatPulse: number;
  musicSync?: MotionMusicSyncSpec;
}> = ({ spec, fallbackTitle, sceneStartSec, beatPulse, musicSync }) => {
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const isPortrait = height > width;
  const sceneDurSec = durationInFrames / fps;
  const sceneEndSec = sceneStartSec + sceneDurSec;

  const palette = resolvePalette(spec.colorKey);
  const splitPalette = resolvePalette(spec.splitColorKey ?? (spec.colorKey === 'YELLOW' ? 'ROYAL_BLUE' : 'YELLOW'));
  const layout: FlatSceneLayoutKind = spec.layout ?? 'LARGE_TYPO_SMALL_ILLUS';
  const energyLevel = spec.energyLevel ?? (spec.musicSection === 'CHORUS' ? 'HIGH' : 'MEDIUM');
  const box = getAdaptiveTypoBox(layout, width, height, isPortrait, spec.textAreaPct ?? 46);

  // Resolve lyric lines for this scene:
  // 1) Explicit scene spec.lyricLines
  // 2) Matching global musicSync.lyrics_cues inside [sceneStartSec, sceneEndSec)
  // 3) Fallback to spec.primaryText / fallbackTitle
  const rawLines: FlatLyricLineItem[] = React.useMemo(() => {
    if (spec.lyricLines && spec.lyricLines.length > 0) {
      return spec.lyricLines;
    }
    if (musicSync?.lyrics_cues && musicSync.lyrics_cues.length > 0) {
      const matched = musicSync.lyrics_cues.filter(
        (c) => c.end_sec > sceneStartSec + 0.1 && c.start_sec < sceneEndSec - 0.1,
      );
      if (matched.length > 0) {
        return matched.map((c) => ({
          text: c.text,
          start_sec: c.start_sec,
          end_sec: c.end_sec,
          words: c.words,
        }));
      }
    }
    return [{ text: spec.primaryText || fallbackTitle }];
  }, [spec.lyricLines, spec.primaryText, fallbackTitle, musicSync?.lyrics_cues, sceneStartSec, sceneEndSec]);

  const resolvedSlices: ResolvedLyricSlice[] = React.useMemo(() => {
    const count = Math.max(1, rawLines.length);
    const defaultSliceFrames = Math.max(12, Math.floor(durationInFrames / count));

    return rawLines.map((line, idx) => {
      let fromF = idx * defaultSliceFrames;
      let durF = idx === count - 1 ? Math.max(12, durationInFrames - fromF) : defaultSliceFrames;
      let startG = sceneStartSec + fromF / fps;
      let endG = sceneStartSec + (fromF + durF) / fps;

      if (typeof line.start_sec === 'number' && typeof line.end_sec === 'number' && line.end_sec > line.start_sec) {
        // Detect if timestamps are global (>= sceneStartSec - 0.5) or scene-relative
        const isGlobal = line.start_sec >= sceneStartSec - 0.5 && sceneStartSec > 0.5;
        const relStart = isGlobal ? Math.max(0, line.start_sec - sceneStartSec) : Math.max(0, line.start_sec);
        const relEnd = isGlobal
          ? Math.min(sceneDurSec, Math.max(relStart + 0.4, line.end_sec - sceneStartSec))
          : Math.min(sceneDurSec, Math.max(relStart + 0.4, line.end_sec));
        fromF = Math.min(durationInFrames - 12, Math.max(0, Math.round(relStart * fps)));
        durF = Math.max(12, Math.min(durationInFrames - fromF, Math.round((relEnd - relStart) * fps)));
        startG = sceneStartSec + relStart;
        endG = sceneStartSec + relEnd;
      }

      return {
        text: line.text,
        fromLocalFrame: fromF,
        durationInFrames: durF,
        startGlobalSec: startG,
        endGlobalSec: endG,
        highlightWords: line.highlight_words,
        words: line.words,
      };
    });
  }, [rawLines, durationInFrames, fps, sceneStartSec, sceneDurSec]);

  return (
    <GraphicTransition kind={spec.transition ?? 'COLOR_TRANSFORM'} palette={palette}>
      {/* Layer 1: Flat Solid Color-Blocking & Geometric Pattern */}
      <FlatGraphicBackdrop
        layout={layout}
        palette={palette}
        splitPalette={splitPalette}
        isPortrait={isPortrait}
        beatPulse={beatPulse}
        energyLevel={energyLevel}
      />

      {/* Layer 2: Depth-Sorted Reusable Flat Vector SVG Objects */}
      <AnimatedObjects objects={spec.objects ?? []} beatPulse={beatPulse} />

      {/* Layer 3: Large Adaptive Vietnamese Kinetic Typography (30–65% canvas visual hero) */}
      {resolvedSlices.map((slice, idx) => (
        <Sequence
          key={`${idx}-${slice.fromLocalFrame}`}
          from={slice.fromLocalFrame}
          durationInFrames={slice.durationInFrames}
          layout="none"
        >
          <SingleLyricBeatSlide
            slice={slice}
            spec={spec}
            palette={palette}
            box={box}
            beatPulse={beatPulse}
            globalStartSec={sceneStartSec}
            isFirstSlice={idx === 0}
          />
        </Sequence>
      ))}

      {/* Layer 4: Subtle Flat Beat Rhythm Strip */}
      <FlatBeatStrip palette={palette} beatPulse={beatPulse} isPortrait={isPortrait} />
    </GraphicTransition>
  );
};
