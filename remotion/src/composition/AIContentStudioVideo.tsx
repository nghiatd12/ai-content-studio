import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import '@fontsource/be-vietnam-pro/vietnamese-400.css';
import '@fontsource/be-vietnam-pro/vietnamese-600.css';
import '@fontsource/be-vietnam-pro/vietnamese-700.css';
import '@fontsource/be-vietnam-pro/vietnamese-800.css';
import '@fontsource/be-vietnam-pro/latin-400.css';
import '@fontsource/be-vietnam-pro/latin-600.css';
import '@fontsource/be-vietnam-pro/latin-700.css';
import '@fontsource/be-vietnam-pro/latin-800.css';
import '@fontsource/source-code-pro/vietnamese-600.css';
import '@fontsource/source-code-pro/latin-600.css';
import '@fontsource/source-code-pro/latin-700.css';

import {
  DEFAULT_THEME,
  computeSceneFrames,
  type MotionCompositionProps,
  type MotionSceneSpec,
  type MotionThemeSpec,
} from './types';
import { SceneBackdrop } from './components/Backdrops';
import { SceneActorsLayer } from './components/Actors';
import {
  AnimatedBackground,
  BeatSyncAnimation,
  LyricsAnimation,
  MusicVisualizer,
  SceneTransition,
  computeBeatPulse,
} from './components/MusicComponents';
import {
  AnimatedSubtitleLayer,
  FootageLayer,
  KineticTypographyLayer,
  SceneHudLayer,
} from './components/TypographyAndMedia';
import { CaptionOverlayLayer, ThreeDSceneStage } from './three';
import { FlatVectorSceneStage } from './flat_vector';
import {
  Layered25DSceneStage,
  LookDevLayer,
  Premium3DCartoonStage,
} from './visual_diversity';
import { Explainer2DSceneStage } from './explainer_2d';

const SingleSceneView: React.FC<{
  scene: MotionSceneSpec;
  theme: MotionThemeSpec;
  globalStartFrame: number;
  totalFrames: number;
  beatSyncEnabled: boolean;
  beatPulse: number;
  showDebugHud: boolean;
  captionOverlay?: MotionCompositionProps['caption_overlay'];
  musicSync?: MotionCompositionProps['music_sync'];
}> = ({
  scene,
  theme,
  globalStartFrame,
  totalFrames,
  beatSyncEnabled,
  beatPulse,
  showDebugHud,
  captionOverlay,
  musicSync,
}) => {
  const localFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const globalFrame = globalStartFrame + localFrame;
  const globalSec = globalFrame / fps;

  // M11.1: Dedicated 2D Process Explainer renderer (layered panning world + cutaway + word-highlight captions)
  if (scene.renderer === 'EXPLAINER_2D') {
    return (
      <AbsoluteFill>
        <Explainer2DSceneStage
          spec={scene.explainer_2d_scene ?? {}}
          fallbackTitle={scene.typography?.headline || scene.title}
          fallbackNarration={scene.narration_text}
        />
        {showDebugHud && (
          <SceneHudLayer
            hud={scene.hud}
            sceneCode={scene.scene_code}
            globalFrame={globalFrame}
            totalFrames={totalFrames}
            theme={theme}
          />
        )}
      </AbsoluteFill>
    );
  }

  // M10.3: Dedicated Flat Vector Music Video renderer (vector-clean Look-Dev, zero 3D overhead)
  if (scene.renderer === 'FLAT_VECTOR_MV') {
    return (
      <AbsoluteFill>
        <LookDevLayer lookDev={scene.look_dev} vectorCleanMode={true}>
          <FlatVectorSceneStage
            spec={scene.flat_vector_scene ?? {}}
            fallbackTitle={scene.typography?.headline || scene.title}
            sceneStartSec={globalStartFrame / fps}
            beatPulse={beatPulse}
            musicSync={musicSync}
          />
        </LookDevLayer>
        {showDebugHud && (
          <SceneHudLayer
            hud={scene.hud}
            sceneCode={scene.scene_code}
            globalFrame={globalFrame}
            totalFrames={totalFrames}
            theme={theme}
          />
        )}
      </AbsoluteFill>
    );
  }

  // M10.4: Dedicated Multi-Plane 2.5D Cinematic Illustration renderer
  if (scene.renderer === 'LAYERED_2_5D') {
    return (
      <AbsoluteFill>
        <Layered25DSceneStage
          spec={scene.layered_25d_scene ?? {}}
          lookDev={scene.look_dev}
          fallbackTitle={scene.typography?.headline || scene.title}
        />
        {showDebugHud && (
          <SceneHudLayer
            hud={scene.hud}
            sceneCode={scene.scene_code}
            globalFrame={globalFrame}
            totalFrames={totalFrames}
            theme={theme}
          />
        )}
      </AbsoluteFill>
    );
  }

  // M10.4: Dedicated Studio-Lit Three.js Premium 3D Cartoon renderer
  if (scene.renderer === 'PREMIUM_3D_CARTOON') {
    return (
      <AbsoluteFill>
        <Premium3DCartoonStage
          spec={scene.cartoon_3d_scene ?? {}}
          lookDev={scene.look_dev}
          fallbackTitle={scene.typography?.headline || scene.title}
        />
        {showDebugHud && (
          <SceneHudLayer
            hud={scene.hud}
            sceneCode={scene.scene_code}
            globalFrame={globalFrame}
            totalFrames={totalFrames}
            theme={theme}
          />
        )}
      </AbsoluteFill>
    );
  }

  // For THREE_2D_IN_3D scenes, ThreeDSceneStage owns its own full-bleed transition & hides debug HUD by default!
  if (scene.renderer === 'THREE_2D_IN_3D') {
    return (
      <BeatSyncAnimation enabled={beatSyncEnabled} beatPulse={beatPulse}>
        <AbsoluteFill>
          <ThreeDSceneStage
            threeScene={scene.three_scene ?? {}}
            typography={scene.typography}
            theme={theme}
            globalSec={globalSec}
            captionOverlay={captionOverlay}
          />
          {beatSyncEnabled && <AnimatedBackground theme={theme} beatPulse={beatPulse} intensity={0.14} />}
          {showDebugHud && (
            <SceneHudLayer
              hud={scene.hud}
              sceneCode={scene.scene_code}
              globalFrame={globalFrame}
              totalFrames={totalFrames}
              theme={theme}
            />
          )}
        </AbsoluteFill>
      </BeatSyncAnimation>
    );
  }

  return (
    <SceneTransition transition={scene.transition_in ?? 'FADE'}>
      <BeatSyncAnimation enabled={beatSyncEnabled} beatPulse={beatPulse}>
        <AbsoluteFill>
          {/* Layer 1: Programmatic vector / parallax backdrop */}
          <SceneBackdrop backdrop={scene.backdrop} theme={theme} />

          {/* Layer 1b: Beat-reactive ambient aurora glow */}
          {beatSyncEnabled && <AnimatedBackground theme={theme} beatPulse={beatPulse} />}

          {/* Layer 2: AI video take (CINEMATIC_AI) or real user footage (REAL_FOOTAGE) */}
          <FootageLayer media={scene.media_layer} />

          {/* Layer 3: Animated SVG actors (moving train, developer character, terminal, floating icons) */}
          <SceneActorsLayer actors={scene.actors} theme={theme} />

          {/* Layer 4: Vietnamese Kinetic Typography */}
          <KineticTypographyLayer typography={scene.typography} theme={theme} />

          {/* Layer 5: Cinematic Vignette */}
          <AbsoluteFill
            style={{
              pointerEvents: 'none',
              boxShadow: 'inset 0 0 130px rgba(4, 6, 14, 0.62)',
            }}
          />
          {showDebugHud && (
            <SceneHudLayer
              hud={scene.hud}
              sceneCode={scene.scene_code}
              globalFrame={globalFrame}
              totalFrames={totalFrames}
              theme={theme}
            />
          )}
        </AbsoluteFill>
      </BeatSyncAnimation>
    </SceneTransition>
  );
};

export const AIContentStudioVideo: React.FC<MotionCompositionProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme: MotionThemeSpec = { ...DEFAULT_THEME, ...(props.theme ?? {}) };
  const scenes = props.scenes ?? [];
  const currentSec = frame / fps;
  const totalSec = durationInFrames / fps;
  const beatSyncEnabled = Boolean(props.music_sync?.enabled);
  const beatPulse = beatSyncEnabled
    ? computeBeatPulse(currentSec, props.music_sync?.beat_markers_sec, props.music_sync?.bpm)
    : 0;

  let cursor = 0;
  const sceneSlices = scenes.map((sc) => {
    const frames = computeSceneFrames(sc.duration_sec, fps);
    const slice = { scene: sc, from: cursor, durationInFrames: frames };
    cursor += frames;
    return slice;
  });

  const voiceVol = props.audio?.voiceover_volume ?? 1.0;
  const songVol = props.audio?.song_volume ?? 1.0;
  const musicVol = props.audio?.music_volume ?? 0.24;
  const duckMusic = props.audio?.duck_music_during_voice ?? true;
  const hasVoice = Boolean(props.audio?.voiceover_url);
  const fadeOutFrames = Math.max(1, Math.round((props.audio?.fade_out_sec ?? 1.5) * fps));

  return (
    <AbsoluteFill
      style={{
        backgroundColor: theme.bg_primary,
        fontFamily: "'Be Vietnam Pro', 'Segoe UI', sans-serif",
      }}
    >
      {sceneSlices.map((slice) => (
        <Sequence
          key={`${slice.scene.scene_id}-${slice.from}`}
          from={slice.from}
          durationInFrames={slice.durationInFrames}
          name={`${slice.scene.scene_code} ${slice.scene.title}`}
        >
          <SingleSceneView
            scene={slice.scene}
            theme={theme}
            globalStartFrame={slice.from}
            totalFrames={durationInFrames}
            beatSyncEnabled={beatSyncEnabled}
            beatPulse={beatPulse}
            showDebugHud={Boolean(props.show_debug_hud)}
            captionOverlay={props.caption_overlay}
            musicSync={props.music_sync}
          />
        </Sequence>
      ))}

      {/* Beat-Synced Music Visualizer (suppressed in FLAT_VECTOR_MUSIC_VIDEO and EXPLAINER_2D) */}
      {beatSyncEnabled &&
        props.production_mode !== 'FLAT_VECTOR_MUSIC_VIDEO' &&
        props.production_mode !== 'EXPLAINER_2D' && (
          <MusicVisualizer
            musicSync={props.music_sync}
            theme={theme}
            currentSec={currentSec}
            totalSec={totalSec}
            beatPulse={beatPulse}
          />
        )}

      {/* Synchronized Singing Lyrics Animation */}
      {beatSyncEnabled &&
        props.production_mode !== 'FLAT_VECTOR_MUSIC_VIDEO' &&
        props.production_mode !== 'EXPLAINER_2D' && (
          <LyricsAnimation
            musicSync={props.music_sync}
            theme={theme}
            currentSec={currentSec}
            beatPulse={beatPulse}
          />
        )}

      {/* Global Synchronized Vietnamese Narration Subtitles (EXPLAINER_2D renders WordHighlightCaption directly) */}
      {props.caption_overlay?.enabled ? (
        <CaptionOverlayLayer captionOverlay={props.caption_overlay} theme={theme} />
      ) : (
        props.production_mode !== 'FLAT_VECTOR_MUSIC_VIDEO' &&
        props.production_mode !== 'EXPLAINER_2D' &&
        props.subtitles && <AnimatedSubtitleLayer subtitles={props.subtitles} theme={theme} />
      )}

      {/* Full Song Audio Track (Singing Vocals + Music for MUSIC_VIDEO / HYBRID) */}
      {props.audio?.song_url && (
        <Audio
          src={props.audio.song_url}
          volume={(f) => {
            const fadeOut = interpolate(
              f,
              [Math.max(0, durationInFrames - fadeOutFrames), durationInFrames],
              [1, 0],
              { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
            );
            return Math.max(0, Math.min(1, songVol * fadeOut));
          }}
        />
      )}

      {/* Synchronized Voiceover Audio */}
      {props.audio?.voiceover_url && (
        <Audio
          src={props.audio.voiceover_url}
          volume={(f) => {
            const fadeOut = interpolate(
              f,
              [Math.max(0, durationInFrames - Math.round(fps * 0.5)), durationInFrames],
              [1, 0],
              { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
            );
            return Math.max(0, Math.min(1, voiceVol * fadeOut));
          }}
        />
      )}

      {/* Synchronized Background Music with Auto-Ducking & Outro Fade */}
      {props.audio?.music_url && (
        <Audio
          src={props.audio.music_url}
          loop
          volume={(f) => {
            const effectiveBase = hasVoice && duckMusic ? musicVol * 0.55 : musicVol;
            const fadeIn = interpolate(f, [0, Math.round(fps * 0.8)], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            const fadeOut = interpolate(
              f,
              [Math.max(0, durationInFrames - fadeOutFrames), durationInFrames],
              [1, 0],
              { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
            );
            return Math.max(0, Math.min(1, effectiveBase * fadeIn * fadeOut));
          }}
        />
      )}

      {/* Optional Sound Effects (SFX) Track */}
      {props.audio?.sfx_url && (
        <Audio
          src={props.audio.sfx_url}
          volume={Math.max(0, Math.min(1.2, props.audio.sfx_volume ?? 0.55))}
        />
      )}
    </AbsoluteFill>
  );
};
