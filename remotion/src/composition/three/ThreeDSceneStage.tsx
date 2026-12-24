import React from 'react';
import { ThreeCanvas } from '@remotion/three';
import { AbsoluteFill, useVideoConfig } from 'remotion';
import type { MotionThemeSpec, MotionTypographySpec } from '../types';
import { AnimatedProps } from './AnimatedProps';
import { CameraRig } from './CameraRig';
import { CharacterController } from './CharacterController';
import { LightingController } from './LightingController';
import { AnimatedTypography, PostProcessing, SceneTransition } from './PostProcessing';
import { ThreeDEnvironment } from './ThreeDEnvironment';
import type { CaptionOverlaySpec, ThreeSceneSpec } from './types';

/**
 * ThreeDSceneStage — composes the complete 2D-in-3D cinematic storytelling scene inside Remotion's
 * frame-accurate ThreeCanvas. Locked to dpr={1} for stability on Intel UHD Graphics 730 (16 GB RAM).
 */
export const ThreeDSceneStage: React.FC<{
  threeScene: ThreeSceneSpec;
  typography: MotionTypographySpec;
  theme: MotionThemeSpec;
  globalSec?: number;
  captionOverlay?: CaptionOverlaySpec | null;
}> = ({ threeScene, typography, theme, globalSec = 0, captionOverlay }) => {
  const { width, height } = useVideoConfig();
  const fov = threeScene.camera?.fov ?? 44;
  const startPos = threeScene.camera?.startPos ?? [0, 2.3, 9.2];

  return (
    <SceneTransition transition={threeScene.transitionStyle ?? 'DEPTH_DISSOLVE'}>
      <PostProcessing spec={threeScene.postProcessing}>
        <AbsoluteFill>
          <ThreeCanvas
            width={width}
            height={height}
            dpr={1}
            camera={{ fov, position: startPos, near: 0.1, far: 120 }}
            gl={{
              antialias: true,
              powerPreference: 'default',
              preserveDrawingBuffer: true,
            }}
          >
            <LightingController spec={threeScene.environment} />
            <CameraRig spec={threeScene.camera} />
            <ThreeDEnvironment spec={threeScene.environment} />
            <AnimatedProps spec={threeScene.environment} />
            <CharacterController
              spec={threeScene.character}
              globalSec={globalSec}
              captionOverlay={captionOverlay}
            />
          </ThreeCanvas>
        </AbsoluteFill>

        {/* Viewer-facing Vietnamese Kinetic Headline (zero debug metadata, auto-wrapped & TikTok-safe) */}
        <AnimatedTypography
          typography={typography}
          theme={theme}
          visible={threeScene.showSceneTitle !== false}
          displayDurationSec={threeScene.titleDurationSec ?? 4.2}
        />
      </PostProcessing>
    </SceneTransition>
  );
};
