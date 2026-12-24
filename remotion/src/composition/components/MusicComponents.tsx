import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import type {
  MotionMusicSyncSpec,
  MotionThemeSpec,
  MusicLyricCue,
  MusicWordTiming,
  TransitionType,
} from '../types';

/** Compute real beat proximity pulse (0..1) from detected beat markers or fallback BPM. */
export function computeBeatPulse(
  currentSec: number,
  beatMarkers?: number[],
  bpm = 108,
): number {
  if (beatMarkers && beatMarkers.length > 0) {
    let minDist = 999;
    for (let i = 0; i < beatMarkers.length; i++) {
      const d = Math.abs(currentSec - beatMarkers[i]);
      if (d < minDist) minDist = d;
      if (beatMarkers[i] > currentSec + 0.35) break;
    }
    if (minDist < 0.22) {
      return Math.pow(1 - minDist / 0.22, 1.8);
    }
    return 0;
  }
  const period = 60 / Math.max(55, bpm || 108);
  const phase = (currentSec % period) / period;
  return phase < 0.25 ? Math.pow(1 - phase / 0.25, 2) : 0;
}

/** 1. AnimatedBackground — beat-reactive cinematic aurora/pulse ambient layer. */
export const AnimatedBackground: React.FC<{
  theme: MotionThemeSpec;
  beatPulse: number;
  intensity?: number;
}> = ({ theme, beatPulse, intensity = 0.22 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const glowOpacity = Math.min(0.45, intensity + beatPulse * 0.22);
  const shiftX = Math.sin(t * 0.6) * 8;
  const shiftY = Math.cos(t * 0.5) * 6;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        opacity: glowOpacity,
        background: `radial-gradient(circle at ${50 + shiftX}% ${42 + shiftY}%, ${theme.accent_primary}88 0%, ${theme.accent_secondary}44 38%, transparent 72%)`,
        mixBlendMode: 'screen',
      }}
    />
  );
};

/** 2. SceneTransition — full-bleed zero-black-border transition component. */
export const SceneTransition: React.FC<{
  transition: TransitionType;
  children: React.ReactNode;
}> = ({ transition, children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, width, height } = useVideoConfig();
  const inFrames = Math.min(12, Math.floor(durationInFrames / 4));
  const outFrames = Math.min(8, Math.floor(durationInFrames / 6));

  const enterP =
    transition === 'CUT' || inFrames <= 0
      ? 1
      : interpolate(frame, [0, inFrames], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
  const exitP =
    transition === 'CUT' || outFrames <= 0
      ? 1
      : interpolate(
          frame,
          [Math.max(0, durationInFrames - outFrames), durationInFrames],
          [1, 0.94],
          { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
        );

  let transform = 'none';
  let filter: string | undefined;

  if (transition === 'SLIDE_LEFT') {
    // Full-bleed overscaled whip-pan so side edges NEVER reveal black borders
    const overscale = interpolate(enterP, [0, 1], [1.18, 1]);
    const tx = interpolate(enterP, [0, 1], [width * 0.06, 0]);
    transform = `scale(${overscale.toFixed(4)}) translateX(${tx.toFixed(1)}px)`;
  } else if (transition === 'SLIDE_UP') {
    const overscale = interpolate(enterP, [0, 1], [1.14, 1]);
    const ty = interpolate(enterP, [0, 1], [height * 0.045, 0]);
    transform = `scale(${overscale.toFixed(4)}) translateY(${ty.toFixed(1)}px)`;
  } else if (transition === 'ZOOM_IN') {
    transform = `scale(${interpolate(enterP, [0, 1], [1.09, 1]).toFixed(4)})`;
  } else if (transition === 'WIPE') {
    transform = `scale(${interpolate(enterP, [0, 1], [1.05, 1]).toFixed(4)})`;
  } else if (transition === 'BEAT_FLASH') {
    transform = `scale(${interpolate(enterP, [0, 1], [1.06, 1]).toFixed(4)})`;
  }

  // Smooth depth brightness/dissolve without dropping to empty black margins
  const brightness =
    transition === 'FADE'
      ? interpolate(enterP, [0, 1], [0.78, 1]) * exitP
      : exitP;
  filter = brightness < 0.995 ? `brightness(${brightness.toFixed(3)})` : undefined;

  // Luminous energy sweep bar for WIPE / SLIDE_LEFT
  const sweepX = interpolate(enterP, [0, 1], [-width * 0.25, width * 1.25]);

  return (
    <AbsoluteFill style={{ overflow: 'hidden', backgroundColor: '#121629' }}>
      <AbsoluteFill style={{ transform, transformOrigin: 'center center', filter }}>
        {children}
      </AbsoluteFill>
      {(transition === 'WIPE' || transition === 'SLIDE_LEFT') && enterP < 0.95 && (
        <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
          <div
            style={{
              position: 'absolute',
              top: 0,
              bottom: 0,
              left: sweepX,
              width: Math.round(width * 0.22),
              background:
                'linear-gradient(90deg, transparent 0%, rgba(139,124,255,0.28) 45%, rgba(85,184,200,0.36) 55%, transparent 100%)',
              opacity: interpolate(enterP, [0, 0.5, 0.95], [0.85, 0.65, 0]),
            }}
          />
        </AbsoluteFill>
      )}
      {transition === 'BEAT_FLASH' && enterP < 0.7 && (
        <AbsoluteFill
          style={{
            pointerEvents: 'none',
            backgroundColor: '#FFFFFF',
            opacity: interpolate(enterP, [0, 0.7], [0.35, 0]),
          }}
        />
      )}
    </AbsoluteFill>
  );
};

/** 3. BeatSyncAnimation — subtle scale & luminance bounce synchronized to real beat markers. */
export const BeatSyncAnimation: React.FC<{
  enabled: boolean;
  beatPulse: number;
  strength?: number;
  children: React.ReactNode;
}> = ({ enabled, beatPulse, strength = 0.022, children }) => {
  if (!enabled) return <AbsoluteFill>{children}</AbsoluteFill>;
  const scale = 1 + beatPulse * strength;
  return (
    <AbsoluteFill
      style={{
        transform: `scale(${scale.toFixed(4)})`,
        transformOrigin: 'center center',
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

/** 4. MusicVisualizer — spectrum bars / wave ribbon / pulse ring driven by real DSP waveform & beats. */
export const MusicVisualizer: React.FC<{
  musicSync?: MotionMusicSyncSpec;
  theme: MotionThemeSpec;
  currentSec: number;
  totalSec: number;
  beatPulse: number;
}> = ({ musicSync, theme, currentSec, totalSec, beatPulse }) => {
  const { width, height } = useVideoConfig();
  if (!musicSync?.enabled || musicSync.visualizer_style === 'NONE') {
    return null;
  }

  const peaks = musicSync.waveform_peaks && musicSync.waveform_peaks.length > 0
    ? musicSync.waveform_peaks
    : [0.25, 0.45, 0.7, 0.55, 0.85, 0.6, 0.4, 0.75];

  const isPortrait = height > width;
  const barCount = isPortrait ? 32 : 48;
  const progressRatio = totalSec > 0 ? Math.max(0, Math.min(1, currentSec / totalSec)) : 0;
  const centerBin = Math.floor(progressRatio * (peaks.length - 1));
  const style = musicSync.visualizer_style ?? 'SPECTRUM_BARS';

  if (style === 'PULSE_RING') {
    const r = (isPortrait ? 130 : 110) + beatPulse * 34;
    return (
      <AbsoluteFill style={{ pointerEvents: 'none', alignItems: 'center', justifyContent: 'center' }}>
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
          <circle
            cx={width * 0.5}
            cy={height * 0.46}
            r={r}
            fill="none"
            stroke={theme.accent_secondary}
            strokeWidth={4 + beatPulse * 4}
            opacity={0.35 + beatPulse * 0.45}
          />
          <circle
            cx={width * 0.5}
            cy={height * 0.46}
            r={r * 1.24}
            fill="none"
            stroke={theme.accent_primary}
            strokeWidth={2}
            strokeDasharray="10 10"
            opacity={0.28 + beatPulse * 0.35}
          />
        </svg>
      </AbsoluteFill>
    );
  }

  const containerW = isPortrait ? width * 0.84 : width * 0.62;
  const maxBarH = isPortrait ? 86 : 72;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: isPortrait ? 265 : 145,
      }}
    >
      <div
        style={{
          width: containerW,
          height: maxBarH,
          display: 'flex',
          alignItems: 'flex-end',
          justifyContent: 'space-between',
          gap: 6,
          padding: '0 12px',
        }}
      >
        {Array.from({ length: barCount }).map((_, idx) => {
          const offset = idx - Math.floor(barCount / 2);
          const sampleIdx =
            ((centerBin + offset) % peaks.length + peaks.length) % peaks.length;
          const baseAmp = peaks[sampleIdx] ?? 0.3;
          const arch = 1 - Math.abs(offset) / (barCount * 0.65);
          const amp = Math.min(1, Math.max(0.12, baseAmp * (0.65 + arch * 0.45) + beatPulse * 0.26));
          const h = Math.round(amp * maxBarH);
          const barColor =
            idx % 2 === 0 ? theme.accent_secondary : theme.accent_primary;
          return (
            <div
              key={idx}
              style={{
                flex: 1,
                height: style === 'WAVE_RIBBON' ? Math.max(8, h * 0.72) : h,
                borderRadius: 99,
                background: `linear-gradient(180deg, ${barColor}, ${theme.accent_primary}88)`,
                opacity: 0.72 + beatPulse * 0.25,
                boxShadow: beatPulse > 0.4 ? `0 0 12px ${barColor}88` : 'none',
              }}
            />
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** 5. WordHighlight — word-level kinetic Vietnamese lyric highlight (real word timings or smooth sweep). */
export const WordHighlight: React.FC<{
  text: string;
  words?: MusicWordTiming[];
  currentSec: number;
  startSec: number;
  endSec: number;
  theme: MotionThemeSpec;
  fontSize: number;
}> = ({ text, words, currentSec, startSec, endSec, theme, fontSize }) => {
  const hasRealWords = Boolean(words && words.length > 0);
  const tokens: Array<{ word: string; start: number; end: number }> = hasRealWords
    ? (words ?? []).map((w) => ({ word: w.word, start: w.start_sec, end: w.end_sec }))
    : (() => {
        const parts = text.trim().split(/\s+/).filter(Boolean);
        const span = Math.max(0.25, endSec - startSec);
        const step = span / Math.max(1, parts.length);
        return parts.map((w, i) => ({
          word: w,
          start: startSec + i * step,
          end: startSec + (i + 1) * step,
        }));
      })();

  return (
    <div
      style={{
        display: 'inline-flex',
        flexWrap: 'wrap',
        justifyContent: 'center',
        gap: '6px 12px',
        fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
        fontSize,
        fontWeight: 800,
        lineHeight: 1.38,
      }}
    >
      {tokens.map((tok, idx) => {
        const isActive = currentSec >= tok.start && currentSec <= tok.end;
        const isSung = currentSec > tok.end;
        return (
          <span
            key={`${tok.word}-${idx}`}
            style={{
              display: 'inline-block',
              color: isActive ? theme.accent_secondary : isSung ? '#FFFFFF' : '#94A3B8',
              transform: isActive ? 'scale(1.08) translateY(-2px)' : 'scale(1)',
              textShadow: isActive
                ? `0 0 26px ${theme.accent_secondary}AA, 0 6px 20px rgba(0,0,0,0.85)`
                : '0 4px 16px rgba(0,0,0,0.75)',
            }}
          >
            {tok.word}
          </span>
        );
      })}
    </div>
  );
};

/** 6. KaraokeText — dual-layer swept-fill Vietnamese karaoke text line with crisp diacritics. */
export const KaraokeText: React.FC<{
  text: string;
  progress: number; // 0..1
  theme: MotionThemeSpec;
  fontSize: number;
}> = ({ text, progress, theme, fontSize }) => {
  const pct = Math.max(0, Math.min(100, progress * 100));
  return (
    <div
      style={{
        position: 'relative',
        display: 'inline-block',
        fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
        fontSize,
        fontWeight: 800,
        lineHeight: 1.38,
        textAlign: 'center',
      }}
    >
      {/* Base unsung text */}
      <span
        style={{
          color: 'rgba(226, 232, 240, 0.45)',
          textShadow: '0 6px 22px rgba(0,0,0,0.8)',
        }}
      >
        {text}
      </span>
      {/* Luminous sung overlay swept left-to-right */}
      <span
        style={{
          position: 'absolute',
          inset: 0,
          color: theme.accent_secondary,
          textShadow: `0 0 24px ${theme.accent_secondary}99`,
          clipPath: `inset(0 ${100 - pct}% 0 0)`,
        }}
      >
        {text}
      </span>
    </div>
  );
};

/** 7. LyricsAnimation — full synchronized singing lyrics display (sentence/word karaoke + context lines). */
export const LyricsAnimation: React.FC<{
  musicSync?: MotionMusicSyncSpec;
  theme: MotionThemeSpec;
  currentSec: number;
  beatPulse: number;
}> = ({ musicSync, theme, currentSec, beatPulse }) => {
  const { width, height, fps } = useVideoConfig();
  const cues: MusicLyricCue[] = musicSync?.lyrics_cues ?? [];
  if (!musicSync?.enabled || cues.length === 0) {
    return null;
  }

  const activeIdx = cues.findIndex((c) => currentSec >= c.start_sec && currentSec <= c.end_sec);
  if (activeIdx < 0) return null;

  const active = cues[activeIdx];
  const prev = activeIdx > 0 ? cues[activeIdx - 1] : null;
  const next = activeIdx + 1 < cues.length ? cues[activeIdx + 1] : null;

  const dur = Math.max(0.25, active.end_sec - active.start_sec);
  const progress = Math.max(0, Math.min(1, (currentSec - active.start_sec) / dur));
  const localFrame = Math.max(0, Math.round((currentSec - active.start_sec) * fps));
  const enter = spring({ frame: localFrame, fps, config: { damping: 16, stiffness: 180 } });

  const isPortrait = height > width;
  const style = musicSync.lyrics_style ?? 'KARAOKE_SWEEP';
  const mainFontSize = isPortrait ? 44 : 40;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        justifyContent: style === 'LYRIC_FOCUS_CENTER' ? 'center' : 'flex-end',
        alignItems: 'center',
        paddingBottom: style === 'LYRIC_FOCUS_CENTER' ? 0 : isPortrait ? 86 : 44,
        paddingLeft: isPortrait ? 48 : 110,
        paddingRight: isPortrait ? 48 : 110,
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: isPortrait ? 980 : 1460,
          padding: '22px 32px',
          borderRadius: 24,
          background: 'rgba(10, 14, 26, 0.84)',
          border: `1.5px solid ${theme.accent_primary}${beatPulse > 0.35 ? 'CC' : '66'}`,
          boxShadow: `0 18px 48px rgba(0, 0, 0, 0.72), 0 0 ${Math.round(beatPulse * 28)}px ${theme.accent_primary}55`,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 10,
          transform: `translateY(${interpolate(enter, [0, 1], [16, 0])}px)`,
          opacity: enter,
        }}
      >
        {active.section_label && (
          <span
            style={{
              padding: '4px 14px',
              borderRadius: 99,
              background: `${theme.accent_primary}28`,
              border: `1px solid ${theme.accent_primary}77`,
              fontFamily: "'Source Code Pro', 'Be Vietnam Pro', monospace",
              fontSize: isPortrait ? 18 : 16,
              fontWeight: 700,
              color: theme.accent_secondary,
              textTransform: 'uppercase',
            }}
          >
            ♪ {active.section_label}
          </span>
        )}

        {style === 'CINEMATIC_LYRIC_STACK' && prev && (
          <div
            style={{
              fontFamily: "'Be Vietnam Pro', sans-serif",
              fontSize: isPortrait ? 24 : 22,
              fontWeight: 600,
              color: 'rgba(148, 163, 184, 0.55)',
              textAlign: 'center',
            }}
          >
            {prev.text}
          </div>
        )}

        {active.words && active.words.length > 0 ? (
          <WordHighlight
            text={active.text}
            words={active.words}
            currentSec={currentSec}
            startSec={active.start_sec}
            endSec={active.end_sec}
            theme={theme}
            fontSize={mainFontSize}
          />
        ) : style === 'KARAOKE_SWEEP' ? (
          <KaraokeText
            text={active.text}
            progress={progress}
            theme={theme}
            fontSize={mainFontSize}
          />
        ) : (
          <WordHighlight
            text={active.text}
            currentSec={currentSec}
            startSec={active.start_sec}
            endSec={active.end_sec}
            theme={theme}
            fontSize={mainFontSize}
          />
        )}

        {next && (
          <div
            style={{
              fontFamily: "'Be Vietnam Pro', sans-serif",
              fontSize: isPortrait ? 24 : 22,
              fontWeight: 600,
              color: 'rgba(203, 213, 225, 0.55)',
              textAlign: 'center',
            }}
          >
            {next.text}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/** 8. VoiceoverSubtitle — crisp Vietnamese narration subtitle component for NARRATION & HYBRID modes. */
export const VoiceoverSubtitle: React.FC<{
  text: string;
  speakerLabel?: string;
  progress?: number;
  theme: MotionThemeSpec;
}> = ({ text, speakerLabel, progress = 1, theme }) => {
  const { width, height } = useVideoConfig();
  if (!text.trim()) return null;
  const isPortrait = height > width;
  const words = text.trim().split(/\s+/);
  const activeIdx = Math.min(words.length - 1, Math.floor(Math.max(0, Math.min(1, progress)) * words.length));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: isPortrait ? 130 : 54,
        paddingLeft: isPortrait ? 48 : 120,
        paddingRight: isPortrait ? 48 : 120,
      }}
    >
      <div
        style={{
          maxWidth: isPortrait ? 960 : 1440,
          padding: '16px 28px',
          borderRadius: 18,
          background: 'rgba(11, 15, 25, 0.86)',
          border: `1.5px solid ${theme.accent_secondary}66`,
          boxShadow: '0 14px 38px rgba(0,0,0,0.65)',
          textAlign: 'center',
        }}
      >
        {speakerLabel && (
          <div
            style={{
              fontFamily: "'Source Code Pro', 'Be Vietnam Pro', monospace",
              fontSize: isPortrait ? 17 : 15,
              fontWeight: 700,
              color: theme.accent_secondary,
              marginBottom: 6,
              textTransform: 'uppercase',
            }}
          >
            {speakerLabel}
          </div>
        )}
        <div
          style={{
            fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
            fontSize: isPortrait ? 33 : 29,
            fontWeight: 700,
            lineHeight: 1.4,
            display: 'inline-flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: '4px 9px',
          }}
        >
          {words.map((w, i) => (
            <span
              key={`${w}-${i}`}
              style={{
                color: i === activeIdx ? theme.accent_secondary : i < activeIdx ? '#FFFFFF' : '#CBD5E1',
              }}
            >
              {w}
            </span>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
