import React from 'react';
import { Composition } from 'remotion';
import { AIContentStudioVideo } from './composition/AIContentStudioVideo';
import {
  DEFAULT_DEMO_PROPS,
  computeTotalFrames,
  type MotionCompositionProps,
} from './composition/types';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AIContentStudioVideo"
      component={AIContentStudioVideo as unknown as React.FC<Record<string, unknown>>}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={computeTotalFrames(DEFAULT_DEMO_PROPS)}
      defaultProps={DEFAULT_DEMO_PROPS as unknown as Record<string, unknown>}
      calculateMetadata={({ props }) => {
        const typed = props as unknown as MotionCompositionProps;
        const fps = typed.fps === 60 ? 60 : 30;
        const width = typed.width || 1080;
        const height = typed.height || 1920;
        return {
          width,
          height,
          fps,
          durationInFrames: computeTotalFrames({ ...typed, fps }),
        };
      }}
    />
  );
};
