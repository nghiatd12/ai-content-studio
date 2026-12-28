import type {
  CaptionEntryEffect,
  CaptionGroupSpec,
  CaptionOverlaySpec,
  CaptionStyleSpec,
  CaptionWordItem,
} from './types';

export interface ResolvedCaptionLayout {
  justifyContent: 'flex-start' | 'center' | 'flex-end';
  paddingTop: number;
  paddingBottom: number;
  padLeft: number;
  padRight: number;
  safeWidthPx: number;
  fontFamily: string;
  fontSize: number;
  maxLines: number;
  entryEffect: CaptionEntryEffect;
}

export interface CaptionEntryMotion {
  opacity: number;
  transform: string;
}

export function splitCaptionGroupIntoLines(group: CaptionGroupSpec): CaptionWordItem[][] {
  const words: CaptionWordItem[] =
    group.words && group.words.length > 0
      ? group.words
      : group.text
          .trim()
          .split(/\s+/)
          .filter(Boolean)
          .map((w) => ({
            word: w,
            start_sec: group.start_sec,
            end_sec: group.end_sec,
            highlight: false,
          }));

  if (words.length === 0) {
    return [];
  }

  const breakSet = new Set(
    (group.line_break_after ?? []).filter((idx) => Number.isInteger(idx) && idx >= 0 && idx < words.length - 1),
  );

  const lines: CaptionWordItem[][] = [[]];
  words.forEach((word, idx) => {
    lines[lines.length - 1].push(word);
    if (breakSet.has(idx)) {
      lines.push([]);
    }
  });

  return lines.filter((line) => line.length > 0);
}

export function computeSafeCaptionFontSize(
  lines: CaptionWordItem[][],
  safeWidthPx: number,
  idealSize: number,
  minSize: number,
  maxLines: number,
): number {
  const flatWords = lines.flat().map((w) => w.word).filter(Boolean);
  if (flatWords.length === 0) {
    return idealSize;
  }

  const longestWordLen = Math.max(...flatWords.map((w) => w.length), 1);
  let size = idealSize;

  // 1. Single longest word must fit comfortably within 90% of safeWidthPx
  const maxForWord = (safeWidthPx * 0.9) / (longestWordLen * 0.64);
  size = Math.min(size, maxForWord);

  // 2. Longest explicit line (or full text when no explicit breaks) must fit within safeWidthPx / maxLines
  if (lines.length > 1) {
    const longestLineChars = Math.max(...lines.map((line) => line.map((w) => w.word).join(' ').length), 1);
    const maxForLine = (safeWidthPx * 0.94) / (longestLineChars * 0.56);
    size = Math.min(size, maxForLine);
  } else {
    const fullText = flatWords.join(' ');
    const estimatedLines = (fullText.length * size * 0.56) / safeWidthPx;
    if (estimatedLines > maxLines) {
      size = size * (maxLines / estimatedLines) * 0.94;
    }
  }

  return Math.max(minSize, Math.round(size));
}

export function resolveCaptionLayout(
  style: CaptionStyleSpec | undefined,
  preset: CaptionOverlaySpec['preset'],
  width: number,
  height: number,
  group: CaptionGroupSpec,
): ResolvedCaptionLayout {
  const isPortrait = height > width;
  const padLeft = Math.round(width * 0.08);
  const padRight = Math.round(width * (isPortrait ? 0.11 : 0.08));
  const safeWidthPx = Math.max(240, width - padLeft - padRight);
  const uiScale = Math.max(0.45, Math.min(1.4, (isPortrait ? width : height) / 1080));

  const position = style?.position ?? 'BOTTOM';
  let justifyContent: 'flex-start' | 'center' | 'flex-end' = 'flex-end';
  let paddingTop = 0;
  let paddingBottom = Math.round(height * (isPortrait ? 0.135 : 0.095));

  if (position === 'TOP') {
    justifyContent = 'flex-start';
    paddingTop = Math.round(height * (isPortrait ? 0.11 : 0.08));
    paddingBottom = 0;
  } else if (position === 'CENTER') {
    justifyContent = 'center';
    paddingTop = 0;
    paddingBottom = 0;
  } else if (position === 'LOWER_THIRD') {
    justifyContent = 'flex-end';
    paddingTop = 0;
    paddingBottom = Math.round(height * (isPortrait ? 0.24 : 0.18));
  }

  const fontFamily =
    style?.font_family === 'SYSTEM_SANS'
      ? "'Segoe UI', system-ui, -apple-system, sans-serif"
      : "'Be Vietnam Pro', 'Segoe UI', sans-serif";

  const presetBaseSize = preset === 'CINEMATIC_CLEAN' ? 44 : 56;
  const requestedBaseSize = style?.font_size ?? presetBaseSize;
  const idealSize = Math.round(requestedBaseSize * uiScale);
  const minSize = Math.max(16, Math.round(22 * uiScale));
  const maxLines = Math.max(1, Math.min(3, style?.max_lines ?? 2));
  const lines = splitCaptionGroupIntoLines(group);
  const fontSize = computeSafeCaptionFontSize(lines, Math.max(180, safeWidthPx - 56), idealSize, minSize, maxLines);

  return {
    justifyContent,
    paddingTop,
    paddingBottom,
    padLeft,
    padRight,
    safeWidthPx,
    fontFamily,
    fontSize,
    maxLines,
    entryEffect: style?.entry_effect ?? 'POP',
  };
}

export function computeCaptionEntryMotion(
  entryEffect: CaptionEntryEffect,
  localFrames: number,
  popSpring: number,
): CaptionEntryMotion {
  const clampedFrames = Math.max(0, localFrames);
  const clampedSpring = Math.max(0, Math.min(1.2, popSpring));

  if (entryEffect === 'NONE' || entryEffect === 'TYPEWRITER') {
    return { opacity: 1, transform: 'none' };
  }
  if (entryEffect === 'FADE') {
    const opacity = Math.min(1, clampedFrames / 8);
    return { opacity, transform: 'none' };
  }
  if (entryEffect === 'SLIDE_UP') {
    const dy = (1 - Math.min(1, clampedSpring)) * 22;
    return {
      opacity: Math.min(1, clampedSpring),
      transform: `translateY(${dy.toFixed(1)}px)`,
    };
  }
  // Default: POP
  const scale = 0.9 + Math.min(1, clampedSpring) * 0.1;
  return {
    opacity: 1,
    transform: `scale(${scale.toFixed(4)})`,
  };
}
