import type { MotionMusicSyncSpec } from '../types';
import type {
  FlatAssetInstanceSpec,
  FlatAssetKind,
  FlatColorKey,
  FlatColorPalette,
  FlatLyricLineItem,
  FlatSceneLayoutKind,
  FlatTransitionKind,
  FlatVectorSceneSpec,
  KineticTypoStyle,
} from './types';

const FLAT_COLOR_PALETTES_MAP: Record<FlatColorKey, FlatColorPalette> = {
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

export const FLAT_ASSET_CATALOG_KINDS: readonly (FlatAssetKind | 'AnimatedObjects')[] = [
  'AnimatedTrain',
  'TrainStation',
  'RailwayTrack',
  'CityBuildings',
  'Moon',
  'Stars',
  'Clouds',
  'Flowers',
  'Smartphone',
  'Computer',
  'Vehicles',
  'Characters',
  'DecorativeShapes',
  'AnimatedObjects',
] as const;

export const FLAT_KINETIC_TYPO_STYLES: readonly KineticTypoStyle[] = [
  'WordReveal',
  'CharacterReveal',
  'LineReveal',
  'ScaleIn',
  'SlideIn',
  'RotateIn',
  'PopAnimation',
  'TextHighlight',
  'KaraokeText',
  'WordByWordHighlight',
  'DynamicTextComposition',
] as const;

export const FLAT_SCENE_LAYOUT_KINDS: readonly FlatSceneLayoutKind[] = [
  'LARGE_TYPO_SMALL_ILLUS',
  'CENTER_HERO_OBJECT',
  'HORIZONTAL_JOURNEY',
  'SPLIT_COMPOSITION',
  'FULL_KINETIC_WORDS',
  'MULTI_OBJECT_COLLAGE',
  'REPEATING_MOTIF_PARADE',
  'MINIMALIST_LYRIC',
  'CHORUS_HIGHLIGHT',
] as const;

export const FLAT_TRANSITION_KINDS: readonly FlatTransitionKind[] = [
  'OBJECT_SWEEP',
  'HORIZONTAL_WIPE',
  'VERTICAL_WIPE',
  'SHAPE_CIRCLE_EXPAND',
  'MASK_REVEAL',
  'TYPOGRAPHY_ZOOM',
  'MATCH_MOVEMENT',
  'COLOR_TRANSFORM',
] as const;

export const VALID_TIMING_SOURCES = [
  'PROVIDER_SYNCED',
  'AUDIO_ANALYSIS_DRAFT',
  'USER_EDITED',
] as const;

function safeNum(value: number | undefined | null, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(1, value));
}

function easeOutCubic(t: number): number {
  const c = clamp01(t);
  return 1 - Math.pow(1 - c, 3);
}

function easeInOutSin(t: number): number {
  const c = clamp01(t);
  return -(Math.cos(Math.PI * c) - 1) / 2;
}

function lerp(p: number, from: number, to: number): number {
  return from + (to - from) * clamp01(p);
}

export function resolveFlatPalette(key?: FlatColorKey): FlatColorPalette {
  if (key && FLAT_COLOR_PALETTES_MAP[key]) return FLAT_COLOR_PALETTES_MAP[key];
  return FLAT_COLOR_PALETTES_MAP.ROYAL_BLUE;
}

// ==================== A. SVG Asset Deterministic Motion ====================

export interface AssetMotionState {
  leftPx: number;
  topPx: number;
  tx: number;
  ty: number;
  scale: number;
  rotation: number;
  opacity: number;
  zIndex: number;
}

export function computeAssetMotionState(
  spec: Partial<FlatAssetInstanceSpec> | undefined,
  frame: number,
  fps: number,
  durationInFrames: number,
  width: number,
  height: number,
  baseWidth: number,
  baseHeight: number,
  beatPulse = 0,
): AssetMotionState {
  const s = spec ?? {};
  const safeFps = Math.max(1, safeNum(fps, 30));
  const safeDur = Math.max(1, Math.round(safeNum(durationInFrames, safeFps * 4)));
  const safeFrame = Math.max(0, Math.min(safeDur - 1, safeNum(frame, 0)));
  const safeW = Math.max(1, safeNum(width, 1920));
  const safeH = Math.max(1, safeNum(height, 1080));
  const safeBaseW = Math.max(1, safeNum(baseWidth, 200));
  const safeBaseH = Math.max(1, safeNum(baseHeight, 200));
  const safeBeat = clamp01(safeNum(beatPulse, 0));

  const t = safeFrame / safeFps;
  const rawP = safeDur > 1 ? clamp01(safeFrame / (safeDur - 1)) : 1;

  const scaleBase = Math.max(0.05, safeNum(s.scale, 1.0));
  const rotBase = safeNum(s.rotation, 0);
  const movement = s.movement ?? 'FLOAT_BOB';
  const dir = s.direction ?? 'LTR';
  const entrance = s.entrance ?? 'POP';
  const exit = s.exit ?? 'NONE';

  const enterP = easeOutCubic(Math.min(1, safeFrame / 14));
  const exitFrames = Math.min(10, Math.max(1, Math.floor(safeDur / 4)));
  const exitStart = Math.max(0, safeDur - exitFrames);
  const exitP =
    exit === 'NONE'
      ? 1
      : safeFrame <= exitStart
        ? 1
        : clamp01(1 - (safeFrame - exitStart) / Math.max(1, safeDur - exitStart));

  let enterTx = 0;
  let enterTy = 0;
  let enterScale = 1;
  let enterOpacity = 1;

  if (entrance === 'POP') {
    enterScale = lerp(enterP, 0.68, 1);
    enterOpacity = enterP;
  } else if (entrance === 'SLIDE_LEFT') {
    enterTx = lerp(enterP, safeW * 0.24, 0);
    enterOpacity = enterP;
  } else if (entrance === 'SLIDE_RIGHT') {
    enterTx = lerp(enterP, -safeW * 0.24, 0);
    enterOpacity = enterP;
  } else if (entrance === 'SLIDE_UP') {
    enterTy = lerp(enterP, safeH * 0.16, 0);
    enterOpacity = enterP;
  } else if (entrance === 'FADE') {
    enterOpacity = enterP;
  }

  let moveTx = 0;
  let moveTy = 0;
  let moveRot = 0;
  let beatScale = 1;

  if (movement === 'GLIDE_HORIZONTAL') {
    const span = safeW * 1.15;
    const eased = easeInOutSin(rawP);
    moveTx = dir === 'RTL' ? lerp(eased, span * 0.52, -span * 0.52) : lerp(eased, -span * 0.52, span * 0.52);
  } else if (movement === 'PARADE_LOOP') {
    const span = safeW * 1.25;
    const cycle = (t * 0.24) % 1;
    moveTx = dir === 'RTL' ? lerp(cycle, span * 0.55, -span * 0.55) : lerp(cycle, -span * 0.55, span * 0.55);
  } else if (movement === 'FLOAT_BOB') {
    moveTy = Math.sin(t * 2.2) * 10;
  } else if (movement === 'BEAT_BOUNCE') {
    beatScale = 1 + safeBeat * 0.1;
    moveTy = -safeBeat * 10;
  } else if (movement === 'ROTATE_SLOW') {
    moveRot = t * 24 + safeBeat * 10;
  }

  const finalScale = Math.max(0.01, scaleBase * enterScale * beatScale * (exit === 'POP' ? Math.max(0.01, exitP) : 1));
  const finalOpacity = clamp01(enterOpacity * (exit === 'FADE' ? exitP : 1));
  const xPct = Math.max(-20, Math.min(120, safeNum(s.xPct, 50)));
  const yPct = Math.max(-20, Math.min(120, safeNum(s.yPct, 50)));
  const leftPx = (xPct / 100) * safeW - safeBaseW / 2;
  const topPx = (yPct / 100) * safeH - safeBaseH / 2;

  return {
    leftPx,
    topPx,
    tx: enterTx + moveTx,
    ty: enterTy + moveTy,
    scale: finalScale,
    rotation: rotBase + moveRot,
    opacity: finalOpacity,
    zIndex: Math.max(0, Math.round(safeNum(s.depthLayer, 2))) * 10,
  };
}

// ==================== B. Kinetic Typography Deterministic Math ====================

export function splitKineticLines(text: string): string[] {
  const normalized = (text ?? '').replace(/\r\n/g, '\n').replace(/\r/g, '\n').normalize('NFC');
  const lines = normalized
    .split('\n')
    .map((line) => line.replace(/[ \t]+/g, ' ').trim())
    .filter((line) => line.length > 0);
  return lines;
}

export function solveKineticFontSize(
  text: string,
  boxWidthPx: number,
  boxHeightPx: number,
  targetLines = 2,
  minPx = 36,
  maxPx = 128,
): number {
  const lines = splitKineticLines(text);
  const safeMin = Math.max(12, safeNum(minPx, 36));
  const safeMax = Math.max(safeMin, safeNum(maxPx, 128));
  if (lines.length === 0) return safeMin;

  const safeW = Math.max(120, safeNum(boxWidthPx, 600));
  const safeH = Math.max(60, safeNum(boxHeightPx, 240));
  const effectiveLines = Math.max(1, Math.max(safeNum(targetLines, 2), lines.length));
  const words = lines.join(' ').split(/\s+/).filter(Boolean);
  const longestWord = Math.max(...words.map((w) => w.length), 1);
  const longestLineChars = Math.max(...lines.map((l) => l.length), 8);

  const byHeight = (safeH / effectiveLines) * 0.72;
  const byLongestWord = (safeW * 0.9) / (longestWord * 0.66);
  const totalCharsPerLine =
    lines.length > 1 ? longestLineChars : Math.max(8, lines[0].length / effectiveLines);
  const byLineWidth = (safeW * 0.92) / (totalCharsPerLine * 0.58);

  const chosen = Math.min(safeMax, byHeight, byLongestWord, byLineWidth);
  return Math.max(safeMin, Math.round(chosen));
}

export interface KineticTypographyFrameState {
  styleKind: KineticTypoStyle;
  lines: string[];
  words: string[];
  opacity: number;
  scale: number;
  translateX: number;
  translateY: number;
  rotationDeg: number;
  clipRightPct: number;
  activeWordIndex: number;
  withinSceneBounds: boolean;
}

export function computeKineticTypographyFrame(
  styleKind: KineticTypoStyle,
  text: string,
  frame: number,
  fps: number,
  durationInFrames: number,
  beatPulse = 0,
  wordsWithTiming?: Array<{ word: string; start_sec: number; end_sec: number }>,
  currentGlobalSec = 0,
): KineticTypographyFrameState {
  const safeFps = Math.max(1, safeNum(fps, 30));
  const safeDur = Math.max(1, Math.round(safeNum(durationInFrames, safeFps * 4)));
  const clampedFrame = Math.max(0, Math.min(safeDur - 1, safeNum(frame, 0)));
  const progress01 = safeDur > 1 ? clamp01(clampedFrame / (safeDur - 1)) : 1;
  const enterP = easeOutCubic(Math.min(1, clampedFrame / 12));
  const safeBeat = clamp01(safeNum(beatPulse, 0));

  const lines = splitKineticLines(text);
  const words = lines.flatMap((line) => line.split(/\s+/).filter(Boolean));

  let opacity = 1;
  let scale = 1;
  let translateX = 0;
  let translateY = 0;
  let rotationDeg = 0;
  let clipRightPct = 0;
  let activeWordIndex = words.length > 0 ? Math.min(words.length - 1, Math.floor(progress01 * words.length)) : -1;

  if (wordsWithTiming && wordsWithTiming.length > 0) {
    const found = wordsWithTiming.findIndex(
      (wt) => currentGlobalSec >= wt.start_sec && currentGlobalSec <= wt.end_sec + 0.12,
    );
    if (found >= 0) activeWordIndex = Math.min(words.length - 1, found);
  }

  switch (styleKind) {
    case 'WordReveal':
      opacity = enterP;
      translateY = lerp(enterP, 34, 0);
      break;
    case 'CharacterReveal':
      opacity = enterP;
      translateY = lerp(enterP, 22, 0);
      break;
    case 'LineReveal':
      clipRightPct = lerp(enterP, 100, 0);
      break;
    case 'ScaleIn':
      opacity = enterP;
      scale = lerp(enterP, 0.55, 1) * (1 + safeBeat * 0.045);
      break;
    case 'SlideIn':
      opacity = enterP;
      translateX = lerp(enterP, -90, 0);
      break;
    case 'RotateIn':
      opacity = enterP;
      rotationDeg = lerp(enterP, -8, 0);
      scale = lerp(enterP, 0.85, 1);
      break;
    case 'PopAnimation':
      opacity = enterP;
      scale = lerp(enterP, 0.25, 1) * (1 + safeBeat * 0.08);
      break;
    case 'TextHighlight':
      opacity = 1;
      scale = 1;
      break;
    case 'KaraokeText':
      opacity = 1;
      break;
    case 'WordByWordHighlight':
    case 'DynamicTextComposition':
      opacity = 1;
      scale = 1.06 + safeBeat * 0.05;
      break;
  }

  return {
    styleKind,
    lines,
    words,
    opacity: clamp01(opacity),
    scale: Math.max(0.01, scale),
    translateX,
    translateY,
    rotationDeg,
    clipRightPct: Math.max(0, Math.min(100, clipRightPct)),
    activeWordIndex,
    withinSceneBounds: clampedFrame >= 0 && clampedFrame < safeDur,
  };
}

// ==================== C. Adaptive Layout Box (16:9 & 9:16) ====================

export interface AdaptiveTypoBox {
  left: number;
  top: number;
  boxWidth: number;
  boxHeight: number;
  align: 'left' | 'center' | 'right';
  targetLines: number;
  maxFontPx: number;
  safeX: number;
  safeTop: number;
  safeBottom: number;
}

export function getAdaptiveTypoBox(
  layout: FlatSceneLayoutKind,
  width: number,
  height: number,
  isPortrait: boolean,
  textAreaPct: number,
): AdaptiveTypoBox {
  const safeW = Math.max(320, safeNum(width, isPortrait ? 1080 : 1920));
  const safeH = Math.max(320, safeNum(height, isPortrait ? 1920 : 1080));
  const clampedPct = Math.max(30, Math.min(65, safeNum(textAreaPct, 46)));
  const safeX = Math.round(safeW * (isPortrait ? 0.08 : 0.065));
  const safeTop = Math.round(safeH * (isPortrait ? 0.11 : 0.08));
  const safeBottom = Math.round(safeH * (isPortrait ? 0.14 : 0.09));
  const innerW = Math.max(120, safeW - safeX * 2);
  const innerH = Math.max(120, safeH - safeTop - safeBottom);

  const clampBox = (
    left: number,
    top: number,
    boxWidth: number,
    boxHeight: number,
    align: 'left' | 'center' | 'right',
    targetLines: number,
    maxFontPx: number,
  ): AdaptiveTypoBox => {
    const safeLeft = Math.max(safeX, Math.min(safeW - safeX - 120, left));
    const safeBoxW = Math.max(120, Math.min(safeW - safeX - safeLeft, boxWidth));
    const safeTopPos = Math.max(safeTop, Math.min(safeH - safeBottom - 80, top));
    const safeBoxH = Math.max(80, Math.min(safeH - safeBottom - safeTopPos, boxHeight));
    return {
      left: safeLeft,
      top: safeTopPos,
      boxWidth: safeBoxW,
      boxHeight: safeBoxH,
      align,
      targetLines,
      maxFontPx,
      safeX,
      safeTop,
      safeBottom,
    };
  };

  switch (layout) {
    case 'LARGE_TYPO_SMALL_ILLUS':
      if (isPortrait) {
        return clampBox(safeX, safeTop, innerW, Math.round(innerH * 0.48), 'left', 3, 108);
      }
      return clampBox(safeX, Math.round(safeH * 0.18), Math.round(safeW * 0.5), Math.round(safeH * 0.64), 'left', 3, 112);

    case 'SPLIT_COMPOSITION':
      if (isPortrait) {
        return clampBox(safeX, safeTop, innerW, Math.round(safeH * 0.36), 'center', 3, 96);
      }
      return clampBox(safeX, Math.round(safeH * 0.16), Math.round(safeW * 0.4), Math.round(safeH * 0.68), 'left', 3, 98);

    case 'HORIZONTAL_JOURNEY':
    case 'REPEATING_MOTIF_PARADE':
      return clampBox(safeX, safeTop, innerW, Math.round(safeH * (isPortrait ? 0.38 : 0.42)), 'center', 2, isPortrait ? 94 : 108);

    case 'CENTER_HERO_OBJECT':
      return clampBox(safeX, safeTop, innerW, Math.round(safeH * 0.28), 'center', 2, isPortrait ? 86 : 94);

    case 'FULL_KINETIC_WORDS':
    case 'CHORUS_HIGHLIGHT':
      return clampBox(
        safeX,
        Math.round(safeH * (isPortrait ? 0.2 : 0.16)),
        innerW,
        Math.round(safeH * (clampedPct / 100)),
        'center',
        isPortrait ? 3 : 2,
        isPortrait ? 118 : 132,
      );

    case 'MULTI_OBJECT_COLLAGE':
      return clampBox(
        safeX,
        Math.round(safeH * (isPortrait ? 0.3 : 0.28)),
        innerW,
        Math.round(safeH * (isPortrait ? 0.36 : 0.42)),
        'center',
        2,
        isPortrait ? 92 : 104,
      );

    case 'MINIMALIST_LYRIC':
    default:
      return clampBox(
        safeX,
        Math.round(safeH * (isPortrait ? 0.28 : 0.24)),
        innerW,
        Math.round(safeH * (isPortrait ? 0.42 : 0.5)),
        'center',
        isPortrait ? 3 : 2,
        isPortrait ? 102 : 116,
      );
  }
}

// ==================== D. Graphic Transitions Deterministic Math ====================

export interface GraphicTransitionState {
  kind: FlatTransitionKind;
  inFrames: number;
  rawProgress: number;
  easedProgress: number;
  contentScale: number;
  contentTranslateX: number;
  overlayActive: boolean;
  overlayOffsetPx: number;
  overlayScale: number;
  overlayOpacity: number;
}

export function computeGraphicTransitionState(
  kind: FlatTransitionKind | undefined,
  frame: number,
  durationInFrames: number,
  width: number,
  height: number,
): GraphicTransitionState {
  const safeKind: FlatTransitionKind = kind ?? 'COLOR_TRANSFORM';
  const safeDur = Math.max(1, Math.round(safeNum(durationInFrames, 30)));
  const safeFrame = Math.max(0, Math.min(safeDur - 1, safeNum(frame, 0)));
  const safeW = Math.max(1, safeNum(width, 1920));
  const safeH = Math.max(1, safeNum(height, 1080));

  const inFrames = Math.min(14, Math.floor(safeDur / 4));
  const rawProgress = inFrames > 0 ? clamp01(safeFrame / inFrames) : 1;
  const easedProgress = easeOutCubic(rawProgress);

  let contentScale = 1;
  let contentTranslateX = 0;
  let overlayActive = false;
  let overlayOffsetPx = 0;
  let overlayScale = 1;
  let overlayOpacity = 0;

  if (safeKind === 'HORIZONTAL_WIPE') {
    overlayActive = rawProgress < 0.98;
    overlayOffsetPx = lerp(easedProgress, 0, safeW * 1.05);
    overlayOpacity = overlayActive ? 1 : 0;
  } else if (safeKind === 'VERTICAL_WIPE') {
    overlayActive = rawProgress < 0.98;
    overlayOffsetPx = lerp(easedProgress, 0, safeH * 1.05);
    overlayOpacity = overlayActive ? 1 : 0;
  } else if (safeKind === 'OBJECT_SWEEP') {
    overlayActive = rawProgress < 0.98;
    overlayOffsetPx = lerp(easedProgress, -safeW * 0.42, safeW * 1.2);
    overlayOpacity = overlayActive ? 1 : 0;
  } else if (safeKind === 'SHAPE_CIRCLE_EXPAND' || safeKind === 'MASK_REVEAL') {
    overlayActive = rawProgress < 0.98;
    overlayScale = lerp(easedProgress, 2.4, 0);
    overlayOpacity = overlayActive ? 1 : 0;
  } else if (safeKind === 'TYPOGRAPHY_ZOOM') {
    contentScale = lerp(easedProgress, 1.14, 1);
  } else if (safeKind === 'MATCH_MOVEMENT') {
    contentScale = lerp(easedProgress, 1.14, 1);
    contentTranslateX = lerp(easedProgress, -safeW * 0.05, 0);
  } else if (safeKind === 'COLOR_TRANSFORM') {
    overlayActive = rawProgress < 0.98;
    overlayOpacity =
      easedProgress <= 0.5
        ? lerp(easedProgress / 0.5, 0.42, 0.14)
        : lerp((easedProgress - 0.5) / 0.5, 0.14, 0);
  }

  return {
    kind: safeKind,
    inFrames,
    rawProgress,
    easedProgress,
    contentScale,
    contentTranslateX,
    overlayActive,
    overlayOffsetPx,
    overlayScale,
    overlayOpacity: clamp01(overlayOpacity),
  };
}

// ==================== E. Composition Duration & Lyrics Timeline ====================

export interface ResolvedFlatLyricSlice {
  text: string;
  lines: string[];
  fromLocalFrame: number;
  durationInFrames: number;
  startGlobalSec: number;
  endGlobalSec: number;
  timingSource: string;
  highlightWords?: string[];
  words?: Array<{ word: string; start_sec: number; end_sec: number }>;
}

export function computeFlatVectorSceneFrames(durationSec: number, fps: number): number {
  const safeFps = Math.max(1, safeNum(fps, 30));
  return Math.max(safeFps, Math.round(Math.max(1.5, safeNum(durationSec, 1.5)) * safeFps));
}

export function computeFlatVectorTotalFrames(
  scenes: Array<{ duration_sec?: number }> | undefined,
  fps: number,
): number {
  const safeFps = Math.max(1, safeNum(fps, 30));
  if (!scenes || scenes.length === 0) {
    return safeFps * 5;
  }
  const total = scenes.reduce((acc, sc) => acc + computeFlatVectorSceneFrames(sc.duration_sec ?? 4, safeFps), 0);
  return Math.max(safeFps * 2, total);
}

export function resolveFlatVectorLyricSlices(
  spec: FlatVectorSceneSpec | undefined,
  fallbackTitle: string,
  sceneStartSec: number,
  durationInFrames: number,
  fps: number,
  musicSync?: MotionMusicSyncSpec,
): ResolvedFlatLyricSlice[] {
  const safeSpec = spec ?? {};
  const safeFps = Math.max(1, safeNum(fps, 30));
  const safeDurF = Math.max(1, Math.round(safeNum(durationInFrames, safeFps * 4)));
  const safeStartSec = Math.max(0, safeNum(sceneStartSec, 0));
  const sceneDurSec = safeDurF / safeFps;
  const sceneEndSec = safeStartSec + sceneDurSec;
  const timingSource = musicSync?.timing_source || 'AUDIO_ANALYSIS_DRAFT';

  let rawLines: FlatLyricLineItem[];
  if (safeSpec.lyricLines && safeSpec.lyricLines.length > 0) {
    rawLines = safeSpec.lyricLines;
  } else if (musicSync?.lyrics_cues && musicSync.lyrics_cues.length > 0) {
    const matched = musicSync.lyrics_cues.filter(
      (c) => c.end_sec > safeStartSec + 0.1 && c.start_sec < sceneEndSec - 0.1,
    );
    rawLines =
      matched.length > 0
        ? matched.map((c) => ({
            text: c.text,
            start_sec: c.start_sec,
            end_sec: c.end_sec,
            words: c.words, // Preserve honest provenance — NEVER fabricate word timings from BPM!
          }))
        : [{ text: safeSpec.primaryText || fallbackTitle || '' }];
  } else {
    rawLines = [{ text: safeSpec.primaryText || fallbackTitle || '' }];
  }

  const count = Math.max(1, rawLines.length);
  const minSliceFrames = Math.min(12, safeDurF);
  const defaultSliceFrames = Math.max(minSliceFrames, Math.floor(safeDurF / count));

  return rawLines.map((line, idx) => {
    let fromF = Math.min(safeDurF - minSliceFrames, idx * defaultSliceFrames);
    let durF = idx === count - 1 ? Math.max(1, safeDurF - fromF) : Math.min(safeDurF - fromF, defaultSliceFrames);
    let startG = safeStartSec + fromF / safeFps;
    let endG = safeStartSec + (fromF + durF) / safeFps;

    if (
      typeof line.start_sec === 'number' &&
      typeof line.end_sec === 'number' &&
      Number.isFinite(line.start_sec) &&
      Number.isFinite(line.end_sec) &&
      line.end_sec > line.start_sec
    ) {
      const isGlobal = line.start_sec >= safeStartSec - 0.5 && safeStartSec > 0.5;
      const relStart = isGlobal ? Math.max(0, line.start_sec - safeStartSec) : Math.max(0, line.start_sec);
      const relEnd = isGlobal
        ? Math.min(sceneDurSec, Math.max(relStart + 0.4, line.end_sec - safeStartSec))
        : Math.min(sceneDurSec, Math.max(relStart + 0.4, line.end_sec));
      fromF = Math.min(Math.max(0, safeDurF - minSliceFrames), Math.max(0, Math.round(relStart * safeFps)));
      durF = Math.max(1, Math.min(safeDurF - fromF, Math.round((relEnd - relStart) * safeFps)));
      startG = safeStartSec + relStart;
      endG = safeStartSec + relEnd;
    }

    const cleanText = (line.text ?? '').normalize('NFC');
    return {
      text: cleanText,
      lines: splitKineticLines(cleanText),
      fromLocalFrame: fromF,
      durationInFrames: durF,
      startGlobalSec: startG,
      endGlobalSec: endG,
      timingSource,
      highlightWords: line.highlight_words,
      words: line.words,
    };
  });
}
