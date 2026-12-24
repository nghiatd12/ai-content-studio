import type { CaptionOverlaySpec, ThreeSceneSpec } from './three/types';
import type { FlatVectorSceneSpec } from './flat_vector/types';
import type {
  Layered25DSceneSpec,
  LookDevSpec,
  Premium3DCartoonSceneSpec,
} from './visual_diversity/types';
import type { Explainer2DSceneSpec } from './explainer_2d/types';

export type ProductionMode =
  | 'MOTION_GRAPHICS'
  | 'CINEMATIC_AI'
  | 'REAL_FOOTAGE'
  | 'FLAT_VECTOR_MUSIC_VIDEO'
  | 'EXPLAINER_2D'
  | 'STYLIZED_3D_STORY';

export type AudioMode = 'MUSIC_VIDEO' | 'NARRATION' | 'HYBRID';

export type TransitionType = 'FADE' | 'SLIDE_LEFT' | 'SLIDE_UP' | 'ZOOM_IN' | 'WIPE' | 'BEAT_FLASH' | 'CUT';

export type BackdropType =
  | 'TECH_CITY'
  | 'SUBWAY_TRAIN'
  | 'DEV_WORKSPACE'
  | 'DATA_GRID'
  | 'COSMOS_GRADIENT'
  | 'FOOTAGE_ONLY';

export type TimeOfDay = 'DAWN' | 'DAY' | 'SUNSET' | 'NIGHT' | 'NEON_NIGHT';

export type ParticleKind = 'NONE' | 'BOKEH' | 'CODE_RAIN' | 'STARS' | 'RAIN_STREAKS';

export type DeveloperPose =
  | 'COMMUTE'
  | 'CODING'
  | 'COFFEE_BREAK'
  | 'DEBUGGING'
  | 'DEPLOY_CELEBRATE'
  | 'WALKING';

export type DeveloperMood = 'FOCUSED' | 'TIRED' | 'HAPPY' | 'EXCITED';

export type IconKind =
  | 'CODE'
  | 'TERMINAL'
  | 'GIT'
  | 'COFFEE'
  | 'BUG'
  | 'ROCKET'
  | 'CLOCK'
  | 'CPU'
  | 'CHECK';

export interface MotionThemeSpec {
  palette_id?: string;
  bg_primary: string;
  bg_secondary: string;
  accent_primary: string;
  accent_secondary: string;
  text_primary: string;
  text_muted: string;
  cinematic_grade?: 'OBSIDIAN_CYBER' | 'SUNSET_CINEMA' | 'TEAL_ORANGE' | 'DEEP_SPACE';
}

export interface MotionBackdropSpec {
  type: BackdropType;
  time_of_day: TimeOfDay;
  parallax_speed?: number;
  particles?: ParticleKind;
}

export interface MotionMediaLayerSpec {
  asset_url?: string | null;
  media_type: 'NONE' | 'VIDEO' | 'IMAGE';
  fit?: 'COVER' | 'CONTAIN';
  ken_burns?: 'NONE' | 'ZOOM_IN' | 'ZOOM_OUT' | 'PAN_LEFT' | 'PAN_RIGHT';
  opacity?: number;
  overlay_dim?: number;
}

export type MotionActorSpec =
  | {
      kind: 'DEVELOPER_CHARACTER';
      pose: DeveloperPose;
      position?: 'CENTER' | 'LEFT' | 'RIGHT' | 'BOTTOM_CENTER';
      scale?: number;
      mood?: DeveloperMood;
      hoodie_color?: string;
    }
  | {
      kind: 'MOVING_TRAIN';
      direction?: 'LTR' | 'RTL';
      speed?: number;
      track_y_pct?: number;
      style?: 'METRO_CYBER' | 'SHINKANSEN';
    }
  | {
      kind: 'FLOATING_ICONS';
      icons: IconKind[];
    }
  | {
      kind: 'CODE_TERMINAL_CARD';
      lines: string[];
      accent_label?: string;
      position?: 'TOP' | 'MIDDLE' | 'LOWER';
    }
  | {
      kind: 'PROGRESS_METRIC_CARD';
      label: string;
      value: string;
      progress_pct: number;
    };

export interface MotionTypographySpec {
  kicker?: string;
  headline: string;
  subheadline?: string;
  animation?: 'SPRING_UP' | 'WORD_POP' | 'TYPEWRITER' | 'SLIDE_SPLIT';
  position?: 'TOP' | 'CENTER' | 'LOWER_THIRD';
  highlight_words?: string[];
}

export interface MotionHudSpec {
  time_badge?: string;
  show_scene_code?: boolean;
  show_progress_bar?: boolean;
}

export interface MotionSceneSpec {
  scene_id: string;
  scene_code: string;
  title: string;
  duration_sec: number;
  narration_text?: string;
  renderer?:
    | 'SVG_2D'
    | 'THREE_2D_IN_3D'
    | 'FLAT_VECTOR_MV'
    | 'LAYERED_2_5D'
    | 'PREMIUM_3D_CARTOON'
    | 'EXPLAINER_2D'
    | 'STYLIZED_3D_STORY';
  transition_in?: TransitionType;
  backdrop: MotionBackdropSpec;
  media_layer?: MotionMediaLayerSpec;
  actors?: MotionActorSpec[];
  three_scene?: ThreeSceneSpec | null;
  flat_vector_scene?: FlatVectorSceneSpec | null;
  layered_25d_scene?: Layered25DSceneSpec | null;
  cartoon_3d_scene?: Premium3DCartoonSceneSpec | null;
  explainer_2d_scene?: Explainer2DSceneSpec | null;
  look_dev?: LookDevSpec | null;
  typography: MotionTypographySpec;
  hud?: MotionHudSpec;
}

export interface SubtitleCueSpec {
  start_sec: number;
  end_sec: number;
  text: string;
}

export interface MotionSubtitleSpec {
  enabled: boolean;
  style?: 'KARAOKE_PILL' | 'CINEMATIC_BAR' | 'MINIMAL_BOTTOM';
  cues: SubtitleCueSpec[];
}

export interface MotionAudioSpec {
  voiceover_url?: string | null;
  voiceover_volume?: number;
  song_url?: string | null;
  song_volume?: number;
  music_url?: string | null;
  music_volume?: number;
  sfx_url?: string | null;
  sfx_volume?: number;
  duck_music_during_voice?: boolean;
  fade_out_sec?: number;
}

export interface MusicWordTiming {
  word: string;
  start_sec: number;
  end_sec: number;
}

export interface MusicLyricCue {
  line_id?: string;
  section_label?: string;
  text: string;
  start_sec: number;
  end_sec: number;
  words?: MusicWordTiming[];
}

export interface MotionMusicSyncSpec {
  enabled: boolean;
  bpm?: number;
  beat_markers_sec?: number[];
  waveform_peaks?: number[];
  visualizer_style?: 'SPECTRUM_BARS' | 'WAVE_RIBBON' | 'PULSE_RING' | 'NONE';
  lyrics_style?: 'KARAOKE_SWEEP' | 'LYRIC_FOCUS_CENTER' | 'CINEMATIC_LYRIC_STACK';
  timing_source?: string;
  lyrics_cues?: MusicLyricCue[];
  hybrid_segments?: Array<{
    segment_id?: string;
    start_sec: number;
    end_sec: number;
    mode: 'SINGING' | 'NARRATION' | 'DIALOGUE' | 'INSTRUMENTAL';
    note?: string;
  }>;
}

export interface MotionCompositionProps {
  title: string;
  production_mode: ProductionMode;
  audio_mode?: AudioMode;
  width: number;
  height: number;
  fps: number;
  show_debug_hud?: boolean;
  theme: MotionThemeSpec;
  audio: MotionAudioSpec;
  subtitles: MotionSubtitleSpec;
  caption_overlay?: CaptionOverlaySpec | null;
  music_sync?: MotionMusicSyncSpec;
  scenes: MotionSceneSpec[];
}

export const DEFAULT_THEME: MotionThemeSpec = {
  palette_id: 'obsidian-cyber',
  bg_primary: '#0B1020',
  bg_secondary: '#171C34',
  accent_primary: '#8B7CFF',
  accent_secondary: '#55B8C8',
  text_primary: '#F3F5F8',
  text_muted: '#9AA4B2',
  cinematic_grade: 'OBSIDIAN_CYBER',
};

export function computeSceneFrames(durationSec: number, fps: number): number {
  return Math.max(fps, Math.round(Math.max(1.5, durationSec) * fps));
}

export function computeTotalFrames(props: MotionCompositionProps): number {
  const fps = props.fps || 30;
  if (!props.scenes || props.scenes.length === 0) {
    return fps * 5;
  }
  const total = props.scenes.reduce((acc, sc) => acc + computeSceneFrames(sc.duration_sec, fps), 0);
  return Math.max(fps * 2, total);
}

export const DEFAULT_DEMO_PROPS: MotionCompositionProps = {
  title: 'Một ngày của lập trình viên',
  production_mode: 'MOTION_GRAPHICS',
  width: 1080,
  height: 1920,
  fps: 30,
  theme: DEFAULT_THEME,
  audio: {
    voiceover_url: null,
    voiceover_volume: 1.0,
    music_url: null,
    music_volume: 0.25,
    duck_music_during_voice: true,
    fade_out_sec: 1.5,
  },
  subtitles: {
    enabled: true,
    style: 'KARAOKE_PILL',
    cues: [
      {
        start_sec: 0.2,
        end_sec: 5.5,
        text: '7 giờ sáng, thành phố công nghệ thức giấc cùng chuyến tàu đầu ngày.',
      },
    ],
  },
  scenes: [
    {
      scene_id: 'demo-1',
      scene_code: 'SC-01',
      title: 'Bình minh thành phố công nghệ',
      duration_sec: 6,
      narration_text: '7 giờ sáng, thành phố công nghệ thức giấc cùng chuyến tàu đầu ngày.',
      transition_in: 'FADE',
      backdrop: {
        type: 'TECH_CITY',
        time_of_day: 'DAWN',
        parallax_speed: 1.0,
        particles: 'BOKEH',
      },
      actors: [
        { kind: 'MOVING_TRAIN', direction: 'LTR', speed: 1.1, track_y_pct: 64, style: 'METRO_CYBER' },
        { kind: 'DEVELOPER_CHARACTER', pose: 'COMMUTE', position: 'BOTTOM_CENTER', scale: 1.0, mood: 'FOCUSED' },
      ],
      typography: {
        kicker: '07:00 · KHỞI ĐẦU NGÀY MỚI',
        headline: 'Một ngày của lập trình viên',
        subheadline: 'Giữa nhịp sống thành phố công nghệ',
        animation: 'WORD_POP',
        position: 'TOP',
        highlight_words: ['lập trình viên'],
      },
      hud: { time_badge: '07:00 AM', show_scene_code: true, show_progress_bar: true },
    },
  ],
};
