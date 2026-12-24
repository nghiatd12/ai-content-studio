export type FlatColorKey =
  | 'NAVY'
  | 'ROYAL_BLUE'
  | 'YELLOW'
  | 'CORAL_RED'
  | 'CYAN'
  | 'MINT_GREEN'
  | 'PURPLE'
  | 'ORANGE';

export interface FlatColorPalette {
  key: FlatColorKey;
  label: string;
  bg: string;
  bgSecondary: string;
  text: string;
  accent: string;
  accentAlt: string;
  outline: string;
}

export const FLAT_COLOR_PALETTES: Record<FlatColorKey, FlatColorPalette> = {
  NAVY: {
    key: 'NAVY',
    label: 'Xanh Navy đậm',
    bg: '#131D3B',
    bgSecondary: '#1E2F5E',
    text: '#F8FAFC',
    accent: '#FFD84D',
    accentAlt: '#38D9E9',
    outline: '#0B1024',
  },
  ROYAL_BLUE: {
    key: 'ROYAL_BLUE',
    label: 'Xanh Hoàng Gia',
    bg: '#2146C7',
    bgSecondary: '#1936A1',
    text: '#FFFFFF',
    accent: '#FFD84D',
    accentAlt: '#5BE3B6',
    outline: '#0E1C54',
  },
  YELLOW: {
    key: 'YELLOW',
    label: 'Vàng Rực Rỡ',
    bg: '#FFD84D',
    bgSecondary: '#FFC12E',
    text: '#131D3B',
    accent: '#FF5A5F',
    accentAlt: '#2146C7',
    outline: '#131D3B',
  },
  CORAL_RED: {
    key: 'CORAL_RED',
    label: 'Đỏ San Hô',
    bg: '#FF5A5F',
    bgSecondary: '#E3454A',
    text: '#FFFFFF',
    accent: '#FFD84D',
    accentAlt: '#131D3B',
    outline: '#240E14',
  },
  CYAN: {
    key: 'CYAN',
    label: 'Xanh Cyan Sáng',
    bg: '#2EC4D6',
    bgSecondary: '#1EA3B4',
    text: '#11182E',
    accent: '#FFD84D',
    accentAlt: '#FFFFFF',
    outline: '#0E2033',
  },
  MINT_GREEN: {
    key: 'MINT_GREEN',
    label: 'Xanh Bạc Hà',
    bg: '#5BE3B6',
    bgSecondary: '#39C899',
    text: '#111C2D',
    accent: '#2146C7',
    accentAlt: '#FF5A5F',
    outline: '#0F2429',
  },
  PURPLE: {
    key: 'PURPLE',
    label: 'Tím Hiện Đại',
    bg: '#7B5CFF',
    bgSecondary: '#6141DE',
    text: '#FFFFFF',
    accent: '#FFD84D',
    accentAlt: '#5BE3B6',
    outline: '#1A1142',
  },
  ORANGE: {
    key: 'ORANGE',
    label: 'Cam Năng Lượng',
    bg: '#FF8A3D',
    bgSecondary: '#E66F20',
    text: '#131D3B',
    accent: '#FFFFFF',
    accentAlt: '#2146C7',
    outline: '#26140A',
  },
};

export type FlatAssetKind =
  | 'AnimatedTrain'
  | 'TrainStation'
  | 'RailwayTrack'
  | 'CityBuildings'
  | 'Moon'
  | 'Stars'
  | 'Clouds'
  | 'Flowers'
  | 'Smartphone'
  | 'Computer'
  | 'Vehicles'
  | 'Characters'
  | 'DecorativeShapes';

export type FlatMovementMode =
  | 'NONE'
  | 'GLIDE_HORIZONTAL'
  | 'FLOAT_BOB'
  | 'BEAT_BOUNCE'
  | 'ROTATE_SLOW'
  | 'PARADE_LOOP';

export type FlatEntranceExitKind =
  | 'NONE'
  | 'POP'
  | 'SLIDE_LEFT'
  | 'SLIDE_RIGHT'
  | 'SLIDE_UP'
  | 'FADE';

export interface FlatAssetInstanceSpec {
  id?: string;
  kind: FlatAssetKind;
  xPct?: number; // 0..100
  yPct?: number; // 0..100
  scale?: number;
  rotation?: number;
  color?: string;
  secondaryColor?: string;
  outlineColor?: string;
  durationSec?: number;
  movement?: FlatMovementMode;
  direction?: 'LTR' | 'RTL' | 'UP' | 'DOWN';
  entrance?: FlatEntranceExitKind;
  exit?: FlatEntranceExitKind;
  depthLayer?: number; // 0..4
  variant?: string;
}

export type KineticTypoStyle =
  | 'WordReveal'
  | 'CharacterReveal'
  | 'LineReveal'
  | 'ScaleIn'
  | 'SlideIn'
  | 'RotateIn'
  | 'PopAnimation'
  | 'TextHighlight'
  | 'KaraokeText'
  | 'WordByWordHighlight'
  | 'DynamicTextComposition';

export type FlatSceneLayoutKind =
  | 'LARGE_TYPO_SMALL_ILLUS'
  | 'CENTER_HERO_OBJECT'
  | 'HORIZONTAL_JOURNEY'
  | 'SPLIT_COMPOSITION'
  | 'FULL_KINETIC_WORDS'
  | 'MULTI_OBJECT_COLLAGE'
  | 'REPEATING_MOTIF_PARADE'
  | 'MINIMALIST_LYRIC'
  | 'CHORUS_HIGHLIGHT';

export type FlatTransitionKind =
  | 'OBJECT_SWEEP'
  | 'HORIZONTAL_WIPE'
  | 'VERTICAL_WIPE'
  | 'SHAPE_CIRCLE_EXPAND'
  | 'MASK_REVEAL'
  | 'TYPOGRAPHY_ZOOM'
  | 'MATCH_MOVEMENT'
  | 'COLOR_TRANSFORM';

export type MusicSectionTag =
  | 'INTRO'
  | 'VERSE'
  | 'PRE_CHORUS'
  | 'CHORUS'
  | 'BRIDGE'
  | 'OUTRO';

export interface FlatLyricLineItem {
  text: string;
  start_sec?: number;
  end_sec?: number;
  highlight_words?: string[];
  words?: Array<{ word: string; start_sec: number; end_sec: number }>;
}

export interface FlatVectorSceneSpec {
  musicSection?: MusicSectionTag;
  colorKey?: FlatColorKey;
  splitColorKey?: FlatColorKey;
  layout?: FlatSceneLayoutKind;
  transition?: FlatTransitionKind;
  typographyStyle?: KineticTypoStyle;
  textAreaPct?: number; // 30..65
  sectionBadge?: string;
  primaryText?: string;
  secondaryText?: string;
  highlightWords?: string[];
  lyricLines?: FlatLyricLineItem[];
  energyLevel?: 'CALM' | 'MEDIUM' | 'HIGH';
  objects?: FlatAssetInstanceSpec[];
}
