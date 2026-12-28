import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {
  computeAssetMotionState,
  computeFlatVectorTotalFrames,
  computeGraphicTransitionState,
  computeKineticTypographyFrame,
  FLAT_ASSET_CATALOG_KINDS,
  FLAT_KINETIC_TYPO_STYLES,
  FLAT_SCENE_LAYOUT_KINDS,
  FLAT_TRANSITION_KINDS,
  getAdaptiveTypoBox,
  resolveFlatPalette,
  resolveFlatVectorLyricSlices,
  solveKineticFontSize,
  splitKineticLines,
  VALID_TIMING_SOURCES,
} from '../src/composition/flat_vector/flatVectorMath.ts';
import type { FlatAssetKind, FlatMovementMode, FlatVectorSceneSpec } from '../src/composition/flat_vector/types.ts';

function assertAllFinite(obj: Record<string, unknown>, label: string): void {
  for (const [key, val] of Object.entries(obj)) {
    if (typeof val === 'number') {
      assert.ok(Number.isFinite(val), `${label}.${key} must be finite, got ${val}`);
    }
  }
}

// ==================== A. 14 SVG Components & Deterministic Motion ====================

test('M10.3-A: all 14 SVG asset components are exported and compute finite motion across boundary frames', () => {
  assert.equal(FLAT_ASSET_CATALOG_KINDS.length, 14);
  const assetsSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/composition/flat_vector/FlatVectorAssets.tsx'),
    'utf-8',
  );
  for (const kind of FLAT_ASSET_CATALOG_KINDS) {
    assert.ok(
      assetsSrc.includes(`export const ${kind}`),
      `FlatVectorAssets.tsx must export component ${kind}`,
    );
  }

  const movements: FlatMovementMode[] = [
    'NONE',
    'GLIDE_HORIZONTAL',
    'FLOAT_BOB',
    'BEAT_BOUNCE',
    'ROTATE_SLOW',
    'PARADE_LOOP',
  ];

  for (const kind of FLAT_ASSET_CATALOG_KINDS) {
    const assetKind = (kind === 'AnimatedObjects' ? 'AnimatedTrain' : kind) as FlatAssetKind;
    for (const movement of movements) {
      for (const frame of [0, 15, 60, 119, -5, 999]) {
        const st = computeAssetMotionState(
          {
            kind: assetKind,
            xPct: 50,
            yPct: 65,
            scale: 1.0,
            rotation: 0,
            movement,
            direction: 'LTR',
            entrance: 'POP',
            exit: 'FADE',
            depthLayer: 2,
          },
          frame,
          30,
          120,
          1920,
          1080,
          300,
          200,
          0.6,
        );
        assertAllFinite(st as unknown as Record<string, unknown>, `${kind}/${movement}/f=${frame}`);
        assert.ok(st.opacity >= 0 && st.opacity <= 1);
        assert.ok(st.scale > 0);
      }
    }
  }
});

test('M10.3-A: asset motion handles missing optional fields and NaN/Infinity edge values safely', () => {
  const edge = computeAssetMotionState(
    {
      xPct: Number.NaN,
      yPct: Number.POSITIVE_INFINITY,
      scale: Number.NaN,
      rotation: Number.NEGATIVE_INFINITY,
    },
    Number.NaN,
    0,
    0,
    0,
    0,
    0,
    0,
    Number.NaN,
  );
  assertAllFinite(edge as unknown as Record<string, unknown>, 'edge');
  assert.ok(edge.opacity >= 0 && edge.opacity <= 1);
  assert.ok(edge.scale > 0);
});

// ==================== B. 11 Kinetic Typography Styles & Vietnamese NFC ====================

test('M10.3-B: all 11 kinetic typography components are exported and produce valid start/mid/end frames', () => {
  assert.equal(FLAT_KINETIC_TYPO_STYLES.length, 11);
  const typoSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/composition/flat_vector/KineticTypography.tsx'),
    'utf-8',
  );
  for (const style of FLAT_KINETIC_TYPO_STYLES) {
    assert.ok(
      typoSrc.includes(`export const ${style}`),
      `KineticTypography.tsx must export component ${style}`,
    );
  }

  const vnText = 'Hành trình sáng tạo\nxuyên qua thành phố tương lai!';
  for (const style of FLAT_KINETIC_TYPO_STYLES) {
    for (const frame of [0, 60, 119]) {
      const st = computeKineticTypographyFrame(style, vnText, frame, 30, 120, 0.5);
      assertAllFinite(st as unknown as Record<string, unknown>, `${style}/f=${frame}`);
      assert.equal(st.withinSceneBounds, true);
      assert.ok(st.opacity >= 0 && st.opacity <= 1);
      assert.ok(st.scale > 0);
      assert.deepEqual(st.lines, ['Hành trình sáng tạo', 'xuyên qua thành phố tương lai!']);
      // Vietnamese diacritics preserved verbatim in NFC
      assert.equal(st.lines[0], 'Hành trình sáng tạo'.normalize('NFC'));
      assert.equal(st.lines[1], 'xuyên qua thành phố tương lai!'.normalize('NFC'));
    }
  }
});

test('M10.3-B: explicit line breaks and Vietnamese diacritics are preserved verbatim', () => {
  const nfdInput = 'Đêm khuya,\nTiếng gõ cửa vang lên!'.normalize('NFD');
  const lines = splitKineticLines(nfdInput);
  assert.equal(lines.length, 2);
  assert.equal(lines[0], 'Đêm khuya,'.normalize('NFC'));
  assert.equal(lines[1], 'Tiếng gõ cửa vang lên!'.normalize('NFC'));

  const fontSize = solveKineticFontSize(nfdInput, 900, 320, 2, 36, 120);
  assert.ok(Number.isFinite(fontSize) && fontSize >= 36 && fontSize <= 120);
});

// ==================== C. 9 Adaptive Layouts (16:9 & 9:16) ====================

test('M10.3-C: all 9 adaptive layouts stay inside safe margins and recompute geometry between 16:9 and 9:16', () => {
  assert.equal(FLAT_SCENE_LAYOUT_KINDS.length, 9);

  for (const layout of FLAT_SCENE_LAYOUT_KINDS) {
    const hBox = getAdaptiveTypoBox(layout, 1920, 1080, false, 48);
    const vBox = getAdaptiveTypoBox(layout, 1080, 1920, true, 48);

    assertAllFinite(hBox as unknown as Record<string, unknown>, `${layout}/16:9`);
    assertAllFinite(vBox as unknown as Record<string, unknown>, `${layout}/9:16`);

    // 16:9 bounds & safe area
    assert.ok(hBox.boxWidth > 0 && hBox.boxHeight > 0);
    assert.ok(hBox.left >= hBox.safeX);
    assert.ok(hBox.left + hBox.boxWidth <= 1920 - hBox.safeX);
    assert.ok(hBox.top >= hBox.safeTop);
    assert.ok(hBox.top + hBox.boxHeight <= 1080 - hBox.safeBottom);

    // 9:16 bounds & safe area
    assert.ok(vBox.boxWidth > 0 && vBox.boxHeight > 0);
    assert.ok(vBox.left >= vBox.safeX);
    assert.ok(vBox.left + vBox.boxWidth <= 1080 - vBox.safeX);
    assert.ok(vBox.top >= vBox.safeTop);
    assert.ok(vBox.top + vBox.boxHeight <= 1920 - vBox.safeBottom);

    // Must actively recompute geometry (never identical box across 16:9 and 9:16)
    assert.notDeepEqual(
      { w: hBox.boxWidth, h: hBox.boxHeight, top: hBox.top, left: hBox.left },
      { w: vBox.boxWidth, h: vBox.boxHeight, top: vBox.top, left: vBox.left },
      `${layout} must adapt geometry between 16:9 and 9:16`,
    );
  }
});

// ==================== D. 8 Graphic Transitions ====================

test('M10.3-D: all 8 graphic transitions are deterministic, finite, and bounded within scene duration', () => {
  assert.equal(FLAT_TRANSITION_KINDS.length, 8);

  for (const kind of FLAT_TRANSITION_KINDS) {
    for (const dur of [1, 4, 10, 120]) {
      const startSt = computeGraphicTransitionState(kind, 0, dur, 1920, 1080);
      const endSt = computeGraphicTransitionState(kind, dur - 1, dur, 1920, 1080);
      const repeatSt = computeGraphicTransitionState(kind, 0, dur, 1920, 1080);

      assertAllFinite(startSt as unknown as Record<string, unknown>, `${kind}/dur=${dur}/start`);
      assertAllFinite(endSt as unknown as Record<string, unknown>, `${kind}/dur=${dur}/end`);
      assert.deepEqual(startSt, repeatSt, `${kind} must be deterministic`);
      assert.ok(startSt.inFrames <= dur, `inFrames (${startSt.inFrames}) must not exceed scene duration (${dur})`);
      assert.ok(startSt.rawProgress >= 0 && startSt.rawProgress <= 1);
      assert.ok(endSt.rawProgress >= 0 && endSt.rawProgress <= 1);
      assert.ok(startSt.contentScale >= 1 && endSt.contentScale >= 1, 'Full-bleed scale >= 1 prevents black borders');
    }
  }
});

// ==================== E. Composition Duration & Lyrics Timeline Provenance ====================

test('M10.3-E: total duration, honest provenance, no-lyrics fallback, and explicit line breaks', () => {
  // 1. Total frames from scenes (9 scenes × 8s @ 30fps = 2160 frames = 72s)
  const nineScenes = Array.from({ length: 9 }, () => ({ duration_sec: 8 }));
  assert.equal(computeFlatVectorTotalFrames(nineScenes, 30), 2160);
  assert.equal(computeFlatVectorTotalFrames([], 30), 150);

  // 2. Preserves all 3 honest timing provenances without fabricating word timings from BPM
  for (const provenance of VALID_TIMING_SOURCES) {
    const slices = resolveFlatVectorLyricSlices(
      {},
      'Tiêu đề dự phòng',
      0,
      240,
      30,
      {
        enabled: true,
        bpm: 120,
        timing_source: provenance,
        lyrics_cues: [
          {
            text: 'Khởi hành chuyến tàu ý tưởng\ngiữa bình minh rực sáng',
            start_sec: 0.0,
            end_sec: 4.0,
          },
        ],
      },
    );
    assert.equal(slices.length, 1);
    assert.equal(slices[0].timingSource, provenance);
    assert.equal(slices[0].words, undefined, 'Must NEVER fabricate word-level timings from BPM');
    assert.deepEqual(slices[0].lines, ['Khởi hành chuyến tàu ý tưởng', 'giữa bình minh rực sáng']);
    assert.ok(slices[0].fromLocalFrame >= 0 && slices[0].fromLocalFrame + slices[0].durationInFrames <= 240);
  }

  // 3. Scene with NO lyrics & missing optional fields falls back cleanly
  const noLyrics = resolveFlatVectorLyricSlices(undefined, 'Cảnh không có lời', 8, 120, 30, undefined);
  assert.equal(noLyrics.length, 1);
  assert.equal(noLyrics[0].text, 'Cảnh không có lời');
  assert.equal(noLyrics[0].fromLocalFrame, 0);
  assert.equal(noLyrics[0].durationInFrames, 120);

  // 4. Shared content spec renders adaptively for 16:9 and 9:16 with identical lyrics & palette
  const sharedSpec: FlatVectorSceneSpec = {
    colorKey: 'YELLOW',
    layout: 'SPLIT_COMPOSITION',
    primaryText: 'Hành trình sáng tạo trong thành phố tương lai',
  };
  assert.equal(resolveFlatPalette(sharedSpec.colorKey).bg, '#FFD84D');
  const hBox = getAdaptiveTypoBox(sharedSpec.layout!, 1920, 1080, false, 48);
  const vBox = getAdaptiveTypoBox(sharedSpec.layout!, 1080, 1920, true, 48);
  assert.equal(hBox.align, 'left');
  assert.equal(vBox.align, 'center');
});
