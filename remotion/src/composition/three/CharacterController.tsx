import React from 'react';
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { AnimatedCharacter } from './AnimatedCharacter';
import type { CaptionOverlaySpec, ThreeCharacterSpec } from './types';

/**
 * CharacterController — drives eased 3D trajectory, articulated walk/gesture cycles,
 * and real audio-timed lip-sync from Caption Engine word timestamps (zero random transforms!).
 */
export const CharacterController: React.FC<{
  spec?: ThreeCharacterSpec;
  globalSec?: number;
  captionOverlay?: CaptionOverlaySpec | null;
}> = ({ spec, globalSec = 0, captionOverlay }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  if (!spec || spec.enabled === false) {
    return null;
  }

  const rawP = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));
  const easedP = Easing.inOut(Easing.cubic)(rawP);
  const start = spec.startPosition ?? [-0.6, 0, 1.4];
  const end = spec.endPosition ?? [0.6, 0, 1.4];

  const x = interpolate(easedP, [0, 1], [start[0], end[0]]);
  const y = interpolate(easedP, [0, 1], [start[1], end[1]]);
  const z = interpolate(easedP, [0, 1], [start[2], end[2]]);

  const tSec = frame / fps;
  const pose = spec.pose ?? 'WALK_CYCLE';
  const isWalking = pose === 'WALK_CYCLE' || pose === 'WALKING' || pose === 'COMMUTING';
  const isCelebrate = pose === 'CELEBRATE_STRIDE' || pose === 'CELEBRATING';
  const cyclesPerSec = isWalking ? 1.45 : 0.75;
  const walkPhase = tSec * cyclesPerSec;

  const bobY = isWalking
    ? Math.abs(Math.sin(walkPhase * Math.PI * 2)) * 0.12
    : isCelebrate
      ? Math.abs(Math.sin(tSec * Math.PI * 2.1)) * 0.2
      : Math.sin(tSec * 2.1) * 0.028;

  const tiltZ = isWalking
    ? Math.sin(walkPhase * Math.PI * 2) * 0.028
    : isCelebrate
      ? Math.sin(tSec * 4.4) * 0.04
      : 0;

  // Real audio-timed lip-sync from words.json timestamps when enabled
  let mouthOpenLevel = 0;
  if (spec.lipSyncEnabled && captionOverlay?.groups?.length) {
    for (const g of captionOverlay.groups) {
      if (globalSec >= g.start_sec && globalSec <= g.end_sec) {
        const activeWord = (g.words ?? []).find(
          (w) => globalSec >= w.start_sec && globalSec <= w.end_sec,
        );
        if (activeWord) {
          const span = Math.max(0.08, activeWord.end_sec - activeWord.start_sec);
          const localNorm = (globalSec - activeWord.start_sec) / span;
          mouthOpenLevel = Math.sin(localNorm * Math.PI);
        }
        break;
      }
    }
  }

  return (
    <AnimatedCharacter
      spec={spec}
      worldPosition={[x, y, z]}
      bobY={bobY}
      tiltZ={tiltZ}
      walkPhase={walkPhase}
      actionProgress={rawP}
      mouthOpenLevel={mouthOpenLevel}
    />
  );
};
