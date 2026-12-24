import React from 'react';
import { AbsoluteFill } from 'remotion';
import { AnimatedCharacter2D, AnimatedObject2D } from './ExplainerActorsAndObjects';
import {
  CalloutLabel,
  CauseEffectConnector,
  DiagramOverlay,
  KineticTitle,
  ProcessArrow,
  WordHighlightCaption,
} from './ExplainerAnnotationsAndCaptions';
import {
  EquipmentCloseupStage,
  ExplainerSceneTransition,
  FullProcessDiagramStage,
  StepIndicatorRail,
  TopDownProcessStage,
} from './ExplainerCompositionsAndTransitions';
import {
  CutawaySection,
  ExplainerCanvas,
  LayeredEnvironment2D,
  resolveExplainerPalette,
} from './ExplainerWorldLayers';
import type { Explainer2DSceneSpec } from './types';

/**
 * M11.1.1 Master Data-Driven Orchestrator for `EXPLAINER_2D` scenes.
 * Supports 5 genuinely distinct composition presets:
 *   - WIDE_EXPLAINER
 *   - DETAILED_CUTAWAY (expanded subterranean/underwater cross-section!)
 *   - TOP_DOWN_PROCESS (90° overhead architectural blueprint view!)
 *   - EQUIPMENT_CLOSEUP (magnified mechanism blueprint focus!)
 *   - FULL_PROCESS_DIAGRAM (animated circular closed-loop diagram!)
 * Plus 5 smooth zero-black-border transitions & persistent StepIndicatorRail.
 */
export const Explainer2DSceneStage: React.FC<{
  spec: Explainer2DSceneSpec;
  fallbackTitle: string;
  fallbackNarration?: string;
}> = ({ spec, fallbackTitle, fallbackNarration }) => {
  const palette = resolveExplainerPalette(spec.themeKey);
  const preset = spec.compositionPreset ?? 'WIDE_EXPLAINER';
  const waterState = spec.cutaway?.basins?.[0]?.waterState ?? 'CLEAN';

  // Enforce crisp visual hierarchy: limit to max 2 essential callouts so mobile frame stays uncluttered
  const trimmedCallouts = (spec.callouts ?? []).slice(0, 2);

  // Detailed Cutaway lifts horizon higher (Y: 46%) and enlarges basin height for true cross-section focus!
  const effectiveCutaway =
    preset === 'DETAILED_CUTAWAY'
      ? {
          ...(spec.cutaway ?? {}),
          horizonYPct: 47,
          basins: (spec.cutaway?.basins ?? []).map((b) => ({
            ...b,
            yPct: 47,
            widthPct: Math.min(82, (b.widthPct || 56) + 18),
            heightPct: Math.min(26, (b.heightPct || 16) + 9),
          })),
        }
      : spec.cutaway;

  const renderWorld = () => {
    if (preset === 'TOP_DOWN_PROCESS') {
      return (
        <>
          <TopDownProcessStage palette={palette} waterState={waterState} />
          {(spec.objects ?? []).map((obj, idx) => (
            <AnimatedObject2D key={obj.id ?? `${obj.kind}-${idx}`} spec={obj} outlineColor={palette.outline} />
          ))}
          {(spec.arrows ?? []).map((arr, idx) => (
            <ProcessArrow key={arr.id ?? `arr-${idx}`} spec={arr} outlineColor={palette.outline} />
          ))}
          {trimmedCallouts.map((co, idx) => (
            <CalloutLabel key={co.id ?? `co-${idx}`} spec={co} outlineColor={palette.outline} />
          ))}
        </>
      );
    }

    if (preset === 'EQUIPMENT_CLOSEUP') {
      return (
        <>
          <EquipmentCloseupStage palette={palette} />
          {(spec.objects ?? []).map((obj, idx) => (
            <AnimatedObject2D
              key={obj.id ?? `${obj.kind}-${idx}`}
              spec={{ ...obj, scale: (obj.scale ?? 1.0) * 1.48 }}
              outlineColor={palette.outline}
            />
          ))}
          {(spec.characters ?? []).map((ch, idx) => (
            <AnimatedCharacter2D
              key={ch.id ?? `char-${idx}`}
              spec={{ ...ch, yPct: 68, scale: (ch.scale ?? 1.0) * 1.25 }}
              outlineColor={palette.outline}
            />
          ))}
          {(spec.arrows ?? []).map((arr, idx) => (
            <ProcessArrow key={arr.id ?? `arr-${idx}`} spec={arr} outlineColor={palette.outline} />
          ))}
          {trimmedCallouts.map((co, idx) => (
            <CalloutLabel key={co.id ?? `co-${idx}`} spec={co} outlineColor={palette.outline} />
          ))}
        </>
      );
    }

    if (preset === 'FULL_PROCESS_DIAGRAM') {
      return (
        <>
          <FullProcessDiagramStage palette={palette} nodes={spec.processNodes} />
          {(spec.characters ?? []).slice(0, 1).map((ch, idx) => (
            <AnimatedCharacter2D
              key={ch.id ?? `char-${idx}`}
              spec={{ ...ch, xPct: 16, yPct: 71, scale: 0.92 }}
              outlineColor={palette.outline}
            />
          ))}
        </>
      );
    }

    // WIDE_EXPLAINER or DETAILED_CUTAWAY
    const horizonY = effectiveCutaway?.horizonYPct ?? 58;
    return (
      <>
        <LayeredEnvironment2D
          palette={palette}
          horizonYPct={horizonY}
          structures={spec.surfaceStructures}
        />
        <CutawaySection palette={palette} config={effectiveCutaway} />
        {(spec.objects ?? []).map((obj, idx) => (
          <AnimatedObject2D
            key={obj.id ?? `${obj.kind}-${idx}`}
            spec={preset === 'DETAILED_CUTAWAY' ? { ...obj, scale: (obj.scale ?? 1.0) * 1.18 } : obj}
            outlineColor={palette.outline}
          />
        ))}
        {(spec.characters ?? []).map((ch, idx) => (
          <AnimatedCharacter2D
            key={ch.id ?? `char-${idx}`}
            spec={preset === 'DETAILED_CUTAWAY' ? { ...ch, yPct: horizonY - 2, scale: 0.85 } : ch}
            outlineColor={palette.outline}
          />
        ))}
        {(spec.arrows ?? []).map((arr, idx) => (
          <ProcessArrow key={arr.id ?? `arr-${idx}`} spec={arr} outlineColor={palette.outline} />
        ))}
        {trimmedCallouts.map((co, idx) => (
          <CalloutLabel key={co.id ?? `co-${idx}`} spec={co} outlineColor={palette.outline} />
        ))}
      </>
    );
  };

  return (
    <ExplainerSceneTransition kind={spec.transitionIn ?? 'CAMERA_PAN'} palette={palette}>
      <AbsoluteFill style={{ backgroundColor: palette.skyTop, overflow: 'hidden' }}>
        <ExplainerCanvas
          cameraMotion={spec.cameraMotion ?? 'PAN_X'}
          panStartPct={spec.cameraPanStartPct ?? -3}
          panEndPct={spec.cameraPanEndPct ?? 3}
          cutawayZoomScale={spec.cutawayZoomScale ?? (preset === 'DETAILED_CUTAWAY' ? 1.12 : 1.14)}
          skyTop={palette.skyTop}
        >
          {renderWorld()}
        </ExplainerCanvas>

        {/* Persistent Step Progress Rail (zero dead gap between steps) */}
        <StepIndicatorRail
          currentStep={spec.stepBadge?.stepNumber ?? spec.sceneIndex ?? 1}
          totalSteps={spec.totalScenes ?? 8}
          palette={palette}
        />

        {/* Single Primary Message Title + Step Badge (Mobile Safe Area) */}
        <KineticTitle
          title={spec.title || fallbackTitle}
          stepBadge={spec.stepBadge}
          palette={palette}
          titleColor={spec.titleColor}
        />

        {spec.causeEffect && (
          <CauseEffectConnector spec={spec.causeEffect} outlineColor={palette.outline} />
        )}

        {/* Word-Highlight Vietnamese Caption in Quiet Lower Safe Area */}
        <WordHighlightCaption
          segments={spec.captionSegments}
          fallbackText={fallbackNarration}
          palette={palette}
        />

        {/* Data-Accurate / Explicitly Illustrative Metric Card (Zero Overlap) */}
        {spec.diagramOverlay && (
          <DiagramOverlay spec={spec.diagramOverlay} outlineColor={palette.outline} />
        )}
      </AbsoluteFill>
    </ExplainerSceneTransition>
  );
};
