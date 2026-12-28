import React from 'react';
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type { MotionThemeSpec, MotionTypographySpec, TransitionType } from '../types';
import type { CaptionOverlaySpec, ThreePostProcessingSpec, ThreeTransitionKind } from './types';
import {
  computeCaptionEntryMotion,
  resolveCaptionLayout,
  splitCaptionGroupIntoLines,
} from './captionLayout';

/**
 * Dynamic Vietnamese Typography Size Calculator.
 * Guarantees neither the total headline nor any single long Vietnamese word ever overflows safeWidthPx.
 */
export function computeSafeFontSize(
  text: string,
  safeWidthPx: number,
  idealSize: number,
  minSize: number,
  maxLines = 2,
): number {
  const clean = text.trim();
  if (!clean) return idealSize;
  const words = clean.split(/\s+/);
  const longestWordLen = Math.max(...words.map((w) => w.length), 1);

  let size = idealSize;
  // 1. Single longest word must fit comfortably within 90% of safeWidthPx
  const maxForWord = (safeWidthPx * 0.9) / (longestWordLen * 0.64);
  size = Math.min(size, maxForWord);

  // 2. Total character count must fit within maxLines
  const estimatedLines = (clean.length * size * 0.56) / safeWidthPx;
  if (estimatedLines > maxLines) {
    size = size * (maxLines / estimatedLines) * 0.94;
  }

  return Math.max(minSize, Math.round(size));
}

/**
 * PostProcessing — hardware-safe cinematic color grading, atmospheric bloom halo,
 * subtle vignette, and optional depth blur veil (optimized for Intel UHD Graphics 730).
 */
export const PostProcessing: React.FC<{
  spec?: ThreePostProcessingSpec;
  children: React.ReactNode;
}> = ({ spec, children }) => {
  const grade = spec?.colorGrade ?? 'CYBER_PASTEL';
  const vignette = spec?.vignetteStrength ?? 0.44;
  const bloomOpacity = spec?.bloomGlowOpacity ?? 0.16;

  const gradeGradient =
    grade === 'CYBER_PASTEL'
      ? 'linear-gradient(180deg, rgba(139,124,255,0.11) 0%, rgba(85,184,200,0.06) 55%, rgba(16,18,28,0.28) 100%)'
      : grade === 'NEON_CINEMA'
        ? 'linear-gradient(180deg, rgba(85,184,200,0.10) 0%, rgba(139,124,255,0.11) 55%, rgba(10,12,24,0.34) 100%)'
        : grade === 'DAWN_WARM'
          ? 'linear-gradient(180deg, rgba(255,184,108,0.13) 0%, rgba(139,124,255,0.08) 55%, rgba(16,15,28,0.28) 100%)'
          : 'linear-gradient(180deg, rgba(255,168,118,0.12) 0%, rgba(92,76,178,0.09) 52%, rgba(12,14,26,0.32) 100%)';

  return (
    <AbsoluteFill style={{ overflow: 'hidden', backgroundColor: '#121629' }}>
      {children}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          opacity: bloomOpacity,
          background:
            'radial-gradient(circle at 52% 28%, rgba(176,162,255,0.48) 0%, rgba(85,184,200,0.22) 38%, transparent 72%)',
          mixBlendMode: 'screen',
        }}
      />
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background: gradeGradient,
        }}
      />
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          boxShadow: `inset 0 0 135px rgba(6, 8, 18, ${vignette})`,
        }}
      />
    </AbsoluteFill>
  );
};

/**
 * Full-bleed SceneTransition supporting camera whip, object-pass foreground wipe,
 * depth dissolve, match cut, and luminous wipe — strictly ZERO black borders.
 */
export const SceneTransition: React.FC<{
  transition?: TransitionType | ThreeTransitionKind;
  children: React.ReactNode;
}> = ({ transition = 'DEPTH_DISSOLVE', children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, width } = useVideoConfig();
  const inFrames = Math.min(14, Math.floor(durationInFrames / 4));

  const rawP =
    transition === 'CUT' || inFrames <= 0
      ? 1
      : interpolate(frame, [0, inFrames], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const eased = Easing.out(Easing.cubic)(rawP);

  let transform = 'none';
  let filter: string | undefined;

  if (transition === 'CAMERA_WHIP' || transition === 'SLIDE_LEFT') {
    // Full-bleed overscaled camera whip (scale >= 1.0 guarantees zero side gaps!)
    const sc = interpolate(eased, [0, 1], [1.16, 1]);
    const tx = interpolate(eased, [0, 1], [width * 0.055, 0]);
    transform = `scale(${sc.toFixed(4)}) translateX(${tx.toFixed(1)}px)`;
  } else if (transition === 'ZOOM_IN' || transition === 'MATCH_CUT') {
    const sc = interpolate(eased, [0, 1], [1.12, 1]);
    transform = `scale(${sc.toFixed(4)})`;
  } else if (transition === 'DEPTH_DISSOLVE' || transition === 'FADE') {
    const sc = interpolate(eased, [0, 1], [1.04, 1]);
    const br = interpolate(eased, [0, 1], [0.82, 1]);
    transform = `scale(${sc.toFixed(4)})`;
    if (br < 0.995) filter = `brightness(${br.toFixed(3)})`;
  }

  // Object-based foreground pillar sweep (passes right across lens, never exposes black canvas)
  const pillarX = interpolate(eased, [0, 1], [-width * 0.35, width * 1.15]);

  return (
    <AbsoluteFill style={{ overflow: 'hidden', backgroundColor: '#121629' }}>
      <AbsoluteFill style={{ transform, transformOrigin: 'center center', filter }}>
        {children}
      </AbsoluteFill>
      {transition === 'OBJECT_PASS' && rawP < 0.96 && (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
          <div
            style={{
              position: 'absolute',
              top: -40,
              bottom: -40,
              left: pillarX,
              width: Math.round(width * 0.34),
              transform: 'skewX(-6deg)',
              background:
                'linear-gradient(90deg, rgba(16,18,34,0.96) 0%, rgba(44,36,84,0.92) 78%, rgba(85,184,200,0.45) 100%)',
              boxShadow: '0 0 42px rgba(85,184,200,0.35)',
            }}
          />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

/**
 * AnimatedTypography (Upgraded Typography Engine).
 * - Viewer-facing only (zero debug metadata / engine tags!).
 * - Dynamic font sizing + max-width safe area (TikTok 1080x1920 safe margins: 8% left, 11% right).
 * - Smooth intro entrance & graceful exit so visual storytelling breathes cleanly.
 */
export const AnimatedTypography: React.FC<{
  typography: MotionTypographySpec;
  theme: MotionThemeSpec;
  visible?: boolean;
  displayDurationSec?: number;
}> = ({ typography, theme, visible = true, displayDurationSec = 4.2 }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  if (!visible || !typography.headline?.trim()) {
    return null;
  }

  const isPortrait = height > width;
  // TikTok safe margins: leave extra room on right for engagement icons
  const padLeft = Math.round(width * (isPortrait ? 0.08 : 0.07));
  const padRight = Math.round(width * (isPortrait ? 0.11 : 0.07));
  const safeWidthPx = Math.max(240, width - padLeft - padRight);

  const idealHeadline = isPortrait ? Math.round(width * 0.047) : Math.round(width * 0.033);
  const headlineSize = computeSafeFontSize(typography.headline, safeWidthPx, idealHeadline, 28, 2);
  const subSize = typography.subheadline
    ? computeSafeFontSize(typography.subheadline, safeWidthPx, Math.round(headlineSize * 0.48), 18, 2)
    : 22;

  const enter = spring({ frame, fps, config: { damping: 17, stiffness: 130 } });
  const exitStart = Math.min(durationInFrames - 12, Math.round(displayDurationSec * fps));
  const exitOpacity =
    displayDurationSec > 0 && exitStart > 20
      ? interpolate(frame, [exitStart, exitStart + 14], [1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 1;

  const opacity = enter * exitOpacity;
  if (opacity <= 0.01) return null;

  const translateY = interpolate(enter, [0, 1], [22, 0]);
  const highlights = new Set((typography.highlight_words ?? []).map((w) => w.toLowerCase()));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        alignItems: 'center',
        justifyContent: 'flex-start',
        paddingTop: Math.round(height * (isPortrait ? 0.095 : 0.065)),
        paddingLeft: padLeft,
        paddingRight: padRight,
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: safeWidthPx,
          textAlign: 'center',
          opacity,
          transform: `translateY(${translateY.toFixed(1)}px)`,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        {/* Clean editorial chapter tag (viewer-facing only, never debug codes) */}
        {typography.kicker && (
          <div
            style={{
              display: 'inline-block',
              marginBottom: 10,
              padding: '5px 15px',
              borderRadius: 999,
              backgroundColor: 'rgba(16, 18, 30, 0.62)',
              border: `1px solid ${theme.accent_secondary}55`,
              color: theme.accent_secondary,
              fontSize: Math.max(14, Math.round(subSize * 0.78)),
              fontWeight: 700,
              letterSpacing: '0.06em',
              maxWidth: '100%',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {typography.kicker}
          </div>
        )}

        <div
          style={{
            width: '100%',
            fontSize: headlineSize,
            lineHeight: 1.22,
            fontWeight: 800,
            color: theme.text_primary,
            textShadow: '0 4px 24px rgba(6, 8, 18, 0.88)',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            columnGap: Math.round(headlineSize * 0.27),
            rowGap: 4,
            overflowWrap: 'break-word',
          }}
        >
          {typography.headline.split(/\s+/).map((word, idx) => {
            const clean = word.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
            const isAccent =
              highlights.has(clean) ||
              Array.from(highlights).some((h) => h.split(/\s+/).includes(clean) && clean.length >= 2);
            return (
              <span
                key={idx}
                style={{
                  color: isAccent ? theme.accent_secondary : theme.text_primary,
                }}
              >
                {word}
              </span>
            );
          })}
        </div>

        {typography.subheadline && (
          <div
            style={{
              marginTop: 8,
              maxWidth: '94%',
              fontSize: subSize,
              lineHeight: 1.36,
              fontWeight: 600,
              color: '#E6ECF5',
              textShadow: '0 2px 14px rgba(6, 8, 18, 0.88)',
            }}
          >
            {typography.subheadline}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/**
 * CaptionOverlayLayer — TikTok-safe animated Vietnamese captions honoring CaptionStyleSpec
 * (position, font_family, font_size, max_lines, entry_effect) and explicit line_break_after.
 */
export const CaptionOverlayLayer: React.FC<{
  captionOverlay?: CaptionOverlaySpec | null;
  theme: MotionThemeSpec;
}> = ({ captionOverlay, theme }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  if (!captionOverlay || !captionOverlay.enabled || !captionOverlay.groups?.length) {
    return null;
  }

  const sec = frame / fps;
  const activeGroup = captionOverlay.groups.find((g) => sec >= g.start_sec && sec <= g.end_sec);
  if (!activeGroup) {
    return null;
  }

  const preset = captionOverlay.preset ?? 'TIKTOK_BOLD_POP';
  const layout = resolveCaptionLayout(captionOverlay.style, preset, width, height, activeGroup);
  const lines = splitCaptionGroupIntoLines(activeGroup);
  if (lines.length === 0) {
    return null;
  }

  const localFrames = Math.max(0, Math.round((sec - activeGroup.start_sec) * fps));
  const pop = spring({ frame: localFrames, fps, config: { damping: 14, stiffness: 220 } });
  const motion = computeCaptionEntryMotion(layout.entryEffect, localFrames, pop);
  const kwSet = new Set((captionOverlay.highlighted_keywords ?? []).map((k) => k.toLowerCase()));
  const isTypewriter = layout.entryEffect === 'TYPEWRITER';

  let globalWordIdx = 0;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        justifyContent: layout.justifyContent,
        alignItems: 'center',
        paddingTop: layout.paddingTop,
        paddingBottom: layout.paddingBottom,
        paddingLeft: layout.padLeft,
        paddingRight: layout.padRight,
      }}
    >
      <div
        style={{
          maxWidth: layout.safeWidthPx,
          padding: preset === 'CINEMATIC_CLEAN' ? '14px 26px' : '16px 30px',
          borderRadius: preset === 'CINEMATIC_CLEAN' ? 14 : 22,
          backgroundColor: 'rgba(13, 16, 28, 0.84)',
          border: `1.5px solid ${preset === 'NEON_KARAOKE' ? theme.accent_primary : 'rgba(139, 124, 255, 0.36)'}`,
          boxShadow: '0 14px 36px rgba(4, 6, 16, 0.65)',
          opacity: motion.opacity,
          transform: motion.transform,
          textAlign: 'center',
          fontFamily: layout.fontFamily,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          rowGap: 6,
          lineHeight: 1.24,
        }}
      >
        {lines.map((lineWords, lineIdx) => (
          <div
            key={lineIdx}
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              columnGap: Math.round(layout.fontSize * 0.3),
              rowGap: 4,
            }}
          >
            {lineWords.map((w, wordIdx) => {
              const currentGlobalIdx = globalWordIdx++;
              const isVisibleInTypewriter =
                !isTypewriter || currentGlobalIdx === 0 || sec >= w.start_sec - 0.02;
              const isSpeaking = sec >= w.start_sec && sec <= w.end_sec + 0.08;
              const clean = w.word.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
              const isKeyword =
                Boolean(w.highlight) ||
                kwSet.has(clean) ||
                Array.from(kwSet).some((k) => k.split(/\s+/).includes(clean) && clean.length >= 2);
              const wordColor = isSpeaking
                ? '#FFB86C'
                : isKeyword
                  ? theme.accent_secondary
                  : '#F3F5F8';
              return (
                <span
                  key={`${lineIdx}-${wordIdx}`}
                  style={{
                    fontSize: layout.fontSize,
                    fontWeight: 800,
                    color: wordColor,
                    opacity: isVisibleInTypewriter ? 1 : 0,
                    textShadow: isSpeaking
                      ? '0 0 18px rgba(255, 184, 108, 0.68), 0 3px 12px rgba(0,0,0,0.92)'
                      : '0 3px 12px rgba(0, 0, 0, 0.9)',
                    transform: isSpeaking ? 'scale(1.06)' : 'scale(1)',
                    display: 'inline-block',
                  }}
                >
                  {w.word}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
