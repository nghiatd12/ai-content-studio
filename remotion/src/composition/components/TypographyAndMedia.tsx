import React from 'react';
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import type {
  MotionHudSpec,
  MotionMediaLayerSpec,
  MotionSubtitleSpec,
  MotionThemeSpec,
  MotionTypographySpec,
} from '../types';

export const FootageLayer: React.FC<{
  media?: MotionMediaLayerSpec;
}> = ({ media }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  if (!media || media.media_type === 'NONE' || !media.asset_url) {
    return null;
  }

  const progress = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  let transform = 'scale(1)';
  if (media.ken_burns === 'ZOOM_IN') {
    transform = `scale(${interpolate(progress, [0, 1], [1.0, 1.12])})`;
  } else if (media.ken_burns === 'ZOOM_OUT') {
    transform = `scale(${interpolate(progress, [0, 1], [1.14, 1.0])})`;
  } else if (media.ken_burns === 'PAN_LEFT') {
    transform = `scale(1.1) translateX(${interpolate(progress, [0, 1], [24, -24])}px)`;
  } else if (media.ken_burns === 'PAN_RIGHT') {
    transform = `scale(1.1) translateX(${interpolate(progress, [0, 1], [-24, 24])}px)`;
  }

  const objectFit = media.fit === 'CONTAIN' ? 'contain' : 'cover';
  const opacity = media.opacity ?? 1.0;
  const dim = media.overlay_dim ?? 0.34;

  return (
    <AbsoluteFill style={{ overflow: 'hidden', opacity }}>
      <AbsoluteFill style={{ transform }}>
        {media.media_type === 'VIDEO' ? (
          <OffthreadVideo
            src={media.asset_url}
            muted
            style={{ width: '100%', height: '100%', objectFit }}
          />
        ) : (
          <Img
            src={media.asset_url}
            style={{ width: '100%', height: '100%', objectFit }}
          />
        )}
      </AbsoluteFill>
      {dim > 0 && (
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, rgba(8,10,18,${Math.min(0.85, dim + 0.14)}) 0%, rgba(8,10,18,${dim * 0.65}) 45%, rgba(8,10,18,${Math.min(0.92, dim + 0.28)}) 100%)`,
          }}
        />
      )}
    </AbsoluteFill>
  );
};

export const KineticTypographyLayer: React.FC<{
  typography: MotionTypographySpec;
  theme: MotionThemeSpec;
}> = ({ typography, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const isPortrait = height > width;

  const kickerEnter = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 150 },
  });
  const headlineEnter = spring({
    frame: Math.max(0, frame - 5),
    fps,
    config: { damping: 14, stiffness: 130 },
  });
  const subEnter = spring({
    frame: Math.max(0, frame - 14),
    fps,
    config: { damping: 18, stiffness: 120 },
  });

  const pos = typography.position ?? 'TOP';
  const containerStyle: React.CSSProperties =
    pos === 'CENTER'
      ? { top: isPortrait ? '28%' : '26%', alignItems: 'center', textAlign: 'center' }
      : pos === 'LOWER_THIRD'
        ? { bottom: isPortrait ? '19%' : '18%', alignItems: 'flex-start', textAlign: 'left' }
        : { top: isPortrait ? '7.5%' : '9%', alignItems: 'center', textAlign: 'center' };

  const highlightSet = new Set(
    (typography.highlight_words ?? []).map((w) => w.trim().toLowerCase()).filter(Boolean),
  );
  const animation = typography.animation ?? 'WORD_POP';
  const headlineFontSize = isPortrait ? 66 : 62;
  const subFontSize = isPortrait ? 30 : 28;
  const words = (typography.headline || '').split(/\s+/).filter(Boolean);

  const renderHeadlineContent = () => {
    if (animation === 'TYPEWRITER') {
      const chars = Math.max(0, Math.floor((frame - 4) * 1.4));
      const full = typography.headline || '';
      return (
        <span>
          {full.slice(0, chars)}
          {chars < full.length && (
            <span style={{ color: theme.accent_secondary }}>|</span>
          )}
        </span>
      );
    }

    if (animation === 'WORD_POP') {
      return (
        <span style={{ display: 'inline-flex', flexWrap: 'wrap', justifyContent: pos === 'LOWER_THIRD' ? 'flex-start' : 'center', gap: '10px 14px' }}>
          {words.map((word, idx) => {
            const wordSpring = spring({
              frame: Math.max(0, frame - 4 - idx * 3),
              fps,
              config: { damping: 13, stiffness: 170 },
            });
            const normalized = word.replace(/[.,!?;:()"'“”]/g, '').toLowerCase();
            const isHighlighted =
              highlightSet.has(normalized) ||
              Array.from(highlightSet).some((h) => h.includes(normalized) && normalized.length >= 3);
            return (
              <span
                key={`${word}-${idx}`}
                style={{
                  display: 'inline-block',
                  transform: `translateY(${interpolate(wordSpring, [0, 1], [28, 0])}px) scale(${interpolate(wordSpring, [0, 1], [0.82, 1])})`,
                  opacity: wordSpring,
                  color: isHighlighted ? theme.accent_secondary : theme.text_primary,
                  textShadow: isHighlighted
                    ? `0 0 28px ${theme.accent_secondary}66`
                    : '0 8px 28px rgba(0,0,0,0.65)',
                }}
              >
                {word}
              </span>
            );
          })}
        </span>
      );
    }

    if (animation === 'SLIDE_SPLIT') {
      const mid = Math.ceil(words.length / 2);
      const line1 = words.slice(0, mid).join(' ');
      const line2 = words.slice(mid).join(' ');
      return (
        <span style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span
            style={{
              display: 'inline-block',
              transform: `translateX(${interpolate(headlineEnter, [0, 1], [-64, 0])}px)`,
              opacity: headlineEnter,
            }}
          >
            {line1}
          </span>
          {line2 && (
            <span
              style={{
                display: 'inline-block',
                color: theme.accent_secondary,
                transform: `translateX(${interpolate(headlineEnter, [0, 1], [64, 0])}px)`,
                opacity: headlineEnter,
              }}
            >
              {line2}
            </span>
          )}
        </span>
      );
    }

    // SPRING_UP
    return (
      <span
        style={{
          display: 'inline-block',
          transform: `translateY(${interpolate(headlineEnter, [0, 1], [40, 0])}px)`,
          opacity: headlineEnter,
        }}
      >
        {typography.headline}
      </span>
    );
  };

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        paddingLeft: isPortrait ? 64 : 88,
        paddingRight: isPortrait ? 64 : 88,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div
        style={{
          position: 'absolute',
          left: isPortrait ? 64 : 88,
          right: isPortrait ? 64 : 88,
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
          ...containerStyle,
        }}
      >
        {typography.kicker && (
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 10,
              padding: '8px 20px',
              borderRadius: 999,
              background: 'rgba(16, 20, 34, 0.78)',
              border: `1.5px solid ${theme.accent_primary}99`,
              transform: `translateY(${interpolate(kickerEnter, [0, 1], [-18, 0])}px)`,
              opacity: kickerEnter,
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 99,
                background: theme.accent_secondary,
              }}
            />
            <span
              style={{
                fontFamily: "'Source Code Pro', 'Be Vietnam Pro', monospace",
                fontSize: isPortrait ? 21 : 19,
                fontWeight: 700,
                letterSpacing: '0.06em',
                color: theme.accent_secondary,
                textTransform: 'uppercase',
              }}
            >
              {typography.kicker}
            </span>
          </div>
        )}

        <h1
          style={{
            margin: 0,
            fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
            fontSize: headlineFontSize,
            fontWeight: 800,
            lineHeight: 1.22,
            letterSpacing: '-0.015em',
            color: theme.text_primary,
            textShadow: '0 10px 34px rgba(0, 0, 0, 0.72)',
            maxWidth: isPortrait ? 940 : 1280,
          }}
        >
          {renderHeadlineContent()}
        </h1>

        {typography.subheadline && (
          <p
            style={{
              margin: 0,
              fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
              fontSize: subFontSize,
              fontWeight: 600,
              lineHeight: 1.45,
              color: '#DCE4F0',
              textShadow: '0 4px 18px rgba(0, 0, 0, 0.8)',
              maxWidth: isPortrait ? 860 : 1060,
              opacity: subEnter,
              transform: `translateY(${interpolate(subEnter, [0, 1], [16, 0])}px)`,
            }}
          >
            {typography.subheadline}
          </p>
        )}

        {/* Glowing accent bar */}
        <div
          style={{
            width: interpolate(headlineEnter, [0, 1], [0, 128]),
            height: 5,
            borderRadius: 99,
            background: `linear-gradient(90deg, ${theme.accent_primary}, ${theme.accent_secondary})`,
            opacity: headlineEnter,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

export const AnimatedSubtitleLayer: React.FC<{
  subtitles: MotionSubtitleSpec;
  theme: MotionThemeSpec;
}> = ({ subtitles, theme }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();

  if (!subtitles?.enabled || !subtitles.cues || subtitles.cues.length === 0) {
    return null;
  }

  const currentSec = frame / fps;
  const activeCue = subtitles.cues.find(
    (c) => currentSec >= c.start_sec && currentSec <= c.end_sec,
  );
  if (!activeCue || !activeCue.text.trim()) {
    return null;
  }

  const cueDuration = Math.max(0.2, activeCue.end_sec - activeCue.start_sec);
  const cueProgress = Math.max(0, Math.min(1, (currentSec - activeCue.start_sec) / cueDuration));
  const localFrame = Math.max(0, Math.round((currentSec - activeCue.start_sec) * fps));
  const enter = spring({ frame: localFrame, fps, config: { damping: 18, stiffness: 200 } });
  const isPortrait = height > width;
  const styleVariant = subtitles.style ?? 'KARAOKE_PILL';
  const words = activeCue.text.trim().split(/\s+/);
  const activeWordIdx = Math.min(words.length - 1, Math.floor(cueProgress * words.length));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: 'none',
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: isPortrait ? 135 : 58,
        paddingLeft: isPortrait ? 52 : 120,
        paddingRight: isPortrait ? 52 : 120,
      }}
    >
      <div
        style={{
          maxWidth: isPortrait ? 960 : 1440,
          padding: styleVariant === 'MINIMAL_BOTTOM' ? '12px 22px' : '18px 30px',
          borderRadius: styleVariant === 'CINEMATIC_BAR' ? 12 : 22,
          background:
            styleVariant === 'MINIMAL_BOTTOM'
              ? 'rgba(7, 10, 18, 0.58)'
              : 'rgba(11, 15, 25, 0.86)',
          border:
            styleVariant === 'KARAOKE_PILL'
              ? `1.5px solid ${theme.accent_primary}70`
              : '1px solid rgba(255,255,255,0.12)',
          boxShadow: '0 14px 40px rgba(0, 0, 0, 0.65)',
          transform: `translateY(${interpolate(enter, [0, 1], [14, 0])}px)`,
          opacity: enter,
          textAlign: 'center',
        }}
      >
        <div
          style={{
            fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
            fontSize: isPortrait ? 34 : 30,
            fontWeight: 700,
            lineHeight: 1.4,
            color: '#F8FAFC',
            display: 'inline-flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: '4px 9px',
          }}
        >
          {styleVariant === 'KARAOKE_PILL'
            ? words.map((w, idx) => {
                const isCurrent = idx === activeWordIdx;
                const isPast = idx < activeWordIdx;
                return (
                  <span
                    key={`${w}-${idx}`}
                    style={{
                      color: isCurrent
                        ? theme.accent_secondary
                        : isPast
                          ? '#FFFFFF'
                          : '#CBD5E1',
                      transform: isCurrent ? 'scale(1.06)' : 'scale(1)',
                      transition: 'none',
                    }}
                  >
                    {w}
                  </span>
                );
              })
            : activeCue.text}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const SceneHudLayer: React.FC<{
  hud?: MotionHudSpec;
  sceneCode: string;
  globalFrame: number;
  totalFrames: number;
  theme: MotionThemeSpec;
}> = ({ hud, sceneCode, globalFrame, totalFrames, theme }) => {
  const { width, height } = useVideoConfig();
  const isPortrait = height > width;
  const pct = totalFrames > 1 ? Math.min(100, (globalFrame / (totalFrames - 1)) * 100) : 0;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {/* Top HUD Pills */}
      <div
        style={{
          position: 'absolute',
          top: isPortrait ? 44 : 28,
          left: isPortrait ? 44 : 44,
          right: isPortrait ? 44 : 44,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        {hud?.time_badge ? (
          <div
            style={{
              padding: '8px 18px',
              borderRadius: 12,
              background: 'rgba(13, 18, 30, 0.76)',
              border: '1px solid rgba(255,255,255,0.14)',
              fontFamily: "'Source Code Pro', 'Be Vietnam Pro', monospace",
              fontSize: isPortrait ? 22 : 18,
              fontWeight: 700,
              color: '#F3F5F8',
            }}
          >
            {hud.time_badge}
          </div>
        ) : (
          <div />
        )}

        {hud?.show_scene_code !== false && (
          <div
            style={{
              padding: '7px 14px',
              borderRadius: 10,
              background: 'rgba(13, 18, 30, 0.72)',
              border: `1px solid ${theme.accent_secondary}66`,
              fontFamily: "'Source Code Pro', monospace",
              fontSize: isPortrait ? 19 : 16,
              fontWeight: 600,
              color: theme.accent_secondary,
            }}
          >
            {sceneCode}
          </div>
        )}
      </div>

      {/* Bottom Cinematic Progress Bar */}
      {hud?.show_progress_bar !== false && (
        <div
          style={{
            position: 'absolute',
            bottom: 0,
            left: 0,
            right: 0,
            height: 8,
            background: 'rgba(255,255,255,0.1)',
          }}
        >
          <div
            style={{
              width: `${pct}%`,
              height: '100%',
              background: `linear-gradient(90deg, ${theme.accent_primary}, ${theme.accent_secondary})`,
            }}
          />
        </div>
      )}
    </AbsoluteFill>
  );
};
