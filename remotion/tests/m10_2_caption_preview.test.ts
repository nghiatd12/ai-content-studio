import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeCaptionEntryMotion,
  resolveCaptionLayout,
  splitCaptionGroupIntoLines,
} from '../src/composition/three/captionLayout.ts';
import type { CaptionGroupSpec } from '../src/composition/three/types.ts';

const SAMPLE_GROUP: CaptionGroupSpec = {
  group_index: 1,
  start_sec: 0.25,
  end_sec: 2.4,
  text: 'Đêm khuya, tiếng gõ vang lên.',
  words: [
    { word: 'Đêm', start_sec: 0.25, end_sec: 0.6 },
    { word: 'khuya,', start_sec: 0.6, end_sec: 0.9 },
    { word: 'tiếng', start_sec: 0.9, end_sec: 1.3 },
    { word: 'gõ', start_sec: 1.3, end_sec: 1.6 },
    { word: 'vang', start_sec: 1.6, end_sec: 2.0 },
    { word: 'lên.', start_sec: 2.0, end_sec: 2.4 },
  ],
  line_break_after: [1],
};

test('M10.2: splitCaptionGroupIntoLines respects explicit line_break_after markers', () => {
  const lines = splitCaptionGroupIntoLines(SAMPLE_GROUP);
  assert.equal(lines.length, 2);
  assert.deepEqual(
    lines.map((line) => line.map((w) => w.word).join(' ')),
    ['Đêm khuya,', 'tiếng gõ vang lên.'],
  );

  const singleLine = splitCaptionGroupIntoLines({ ...SAMPLE_GROUP, line_break_after: [] });
  assert.equal(singleLine.length, 1);
  assert.equal(singleLine[0].length, 6);
});

test('M10.2: resolveCaptionLayout maps position, font_family, and preview scaling safely', () => {
  const top = resolveCaptionLayout(
    { position: 'TOP', font_family: 'SYSTEM_SANS', font_size: 60, max_lines: 2, entry_effect: 'FADE' },
    'TIKTOK_BOLD_POP',
    1080,
    1920,
    SAMPLE_GROUP,
  );
  assert.equal(top.justifyContent, 'flex-start');
  assert.ok(top.paddingTop > 0);
  assert.equal(top.paddingBottom, 0);
  assert.ok(top.fontFamily.includes('system-ui'));
  assert.equal(top.entryEffect, 'FADE');

  const center = resolveCaptionLayout({ position: 'CENTER' }, 'CINEMATIC_CLEAN', 1080, 1920, SAMPLE_GROUP);
  assert.equal(center.justifyContent, 'center');

  const lowerThird = resolveCaptionLayout(
    { position: 'LOWER_THIRD', font_family: 'BE_VIETNAM_PRO', font_size: 56 },
    'TIKTOK_BOLD_POP',
    540,
    960,
    SAMPLE_GROUP,
  );
  const fullBottom = resolveCaptionLayout(
    { position: 'BOTTOM', font_family: 'BE_VIETNAM_PRO', font_size: 56 },
    'TIKTOK_BOLD_POP',
    1080,
    1920,
    SAMPLE_GROUP,
  );
  assert.equal(lowerThird.justifyContent, 'flex-end');
  assert.ok(lowerThird.paddingBottom > Math.round(960 * 0.2));
  assert.ok(lowerThird.fontSize < fullBottom.fontSize, '540x960 preview should scale font down proportionally');
  assert.ok(lowerThird.fontFamily.includes('Be Vietnam Pro'));
});

test('M10.2: computeCaptionEntryMotion supports NONE, FADE, SLIDE_UP, POP, TYPEWRITER', () => {
  assert.deepEqual(computeCaptionEntryMotion('NONE', 0, 0), { opacity: 1, transform: 'none' });
  assert.deepEqual(computeCaptionEntryMotion('TYPEWRITER', 2, 0.3), { opacity: 1, transform: 'none' });

  const fadeMid = computeCaptionEntryMotion('FADE', 4, 0.5);
  assert.equal(fadeMid.opacity, 0.5);
  assert.equal(fadeMid.transform, 'none');

  const slideStart = computeCaptionEntryMotion('SLIDE_UP', 0, 0);
  assert.equal(slideStart.opacity, 0);
  assert.ok(slideStart.transform.startsWith('translateY('));

  const popStart = computeCaptionEntryMotion('POP', 0, 0);
  assert.equal(popStart.opacity, 1);
  assert.equal(popStart.transform, 'scale(0.9000)');
});
