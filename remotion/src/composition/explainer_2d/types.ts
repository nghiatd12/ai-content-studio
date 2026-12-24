export type ExplainerThemeKey =
  | 'BIO_FILTRATION_GARDEN'
  | 'AQUAPONICS_LOOP'
  | 'SOLAR_MICROGRID'
  | 'WATER_CYCLE_BASIN';

export interface ExplainerPalette {
  skyTop: string;
  skyBottom: string;
  hillFar: string;
  grass: string;
  soilTop: string;
  soilBody: string;
  outline: string;
  accentTitle: string;
  accentHighlight: string;
}

export const EXPLAINER_PALETTES: Record<ExplainerThemeKey, ExplainerPalette> = {
  BIO_FILTRATION_GARDEN: {
    skyTop: '#7CC2F2',
    skyBottom: '#CBEAFF',
    hillFar: '#79BF67',
    grass: '#88C454',
    soilTop: '#5E4232',
    soilBody: '#7D5C48',
    outline: '#1D1E26',
    accentTitle: '#FF6B35',
    accentHighlight: '#FFD43B',
  },
  AQUAPONICS_LOOP: {
    skyTop: '#6EC1F5',
    skyBottom: '#C5EBFF',
    hillFar: '#66B56E',
    grass: '#7BC258',
    soilTop: '#5B4030',
    soilBody: '#785845',
    outline: '#1B1F2A',
    accentTitle: '#2ECC71',
    accentHighlight: '#FFD43B',
  },
  SOLAR_MICROGRID: {
    skyTop: '#60A5FA',
    skyBottom: '#DBEAFE',
    hillFar: '#64748B',
    grass: '#65A30D',
    soilTop: '#475569',
    soilBody: '#64748B',
    outline: '#18181B',
    accentTitle: '#F59E0B',
    accentHighlight: '#FDE047',
  },
  WATER_CYCLE_BASIN: {
    skyTop: '#74C0FC',
    skyBottom: '#E7F5FF',
    hillFar: '#51CF66',
    grass: '#74B816',
    soilTop: '#6B4F3B',
    soilBody: '#8A6950',
    outline: '#1A1C24',
    accentTitle: '#228BE6',
    accentHighlight: '#FFD43B',
  },
};

export type ExplainerObjectKind =
  | 'FISH_SCHOOL'
  | 'ALGAE_CLUSTER'
  | 'OXYGEN_BUBBLES'
  | 'WATER_PUMP'
  | 'FILTER_MEDIA'
  | 'SOLAR_PANEL'
  | 'BATTERY_BANK'
  | 'BIOGAS_DIGESTER'
  | 'CROP_PLANT'
  | 'STORAGE_TANK'
  | 'SENSOR_GAUGE'
  | 'VALVE_WHEEL'
  | 'WHEELBARROW'
  | 'NUTRIENT_DROP';

export type ExplainerObjectState = 'IDLE' | 'ACTIVE' | 'GROWING' | 'WARNING' | 'OPTIMAL';

export type ExplainerCompositionPreset =
  | 'WIDE_EXPLAINER'
  | 'DETAILED_CUTAWAY'
  | 'TOP_DOWN_PROCESS'
  | 'EQUIPMENT_CLOSEUP'
  | 'FULL_PROCESS_DIAGRAM';

export type ExplainerTransitionKind =
  | 'CAMERA_PAN'
  | 'CAMERA_ZOOM'
  | 'OBJECT_TRANSITION'
  | 'DIAGRAM_TRANSITION'
  | 'STEP_INDICATOR_TRANSITION';

export type ExplainerCharAction =
  | 'IDLE'
  | 'WALK'
  | 'WALKING'
  | 'POINT'
  | 'POINTING'
  | 'INSPECT'
  | 'INSPECTING'
  | 'OPERATE_VALVE'
  | 'OPERATING_EQUIPMENT'
  | 'EXPLAINING'
  | 'REACTING'
  | 'CARRY'
  | 'CELEBRATE';

export interface ExplainerCharacterSpec {
  id?: string;
  name?: string;
  xPct: number; // 0..100
  yPct?: number; // default ~55 (standing on surface)
  action: ExplainerCharAction;
  facing?: 'LEFT' | 'RIGHT';
  shirtColor?: string;
  hatStyle?: 'HARDHAT' | 'CAP' | 'SUNHAT' | 'NONE';
  scale?: number;
}

export interface ExplainerObjectSpec {
  id?: string;
  kind: ExplainerObjectKind;
  xPct: number;
  yPct: number;
  scale?: number;
  state?: ExplainerObjectState;
  label?: string;
}

export interface CutawayPipeSpec {
  points: Array<[number, number]>; // percentage coordinates [xPct, yPct]
  fluidColor?: string;
  flowActive?: boolean;
  thickness?: number;
}

export interface CutawayBasinSpec {
  xPct: number;
  yPct: number;
  widthPct: number;
  heightPct: number;
  waterState: 'TURBID' | 'FILTERING' | 'CLEAN' | 'OXYGENATED';
  bubbleDensity?: number; // 0..1
  label?: string;
}

export interface CutawayConfigSpec {
  enabled?: boolean;
  horizonYPct?: number; // default 58
  showSoilStrata?: boolean;
  showRootSystems?: boolean;
  rootGrowth?: number; // 0.3..1.2
  basins?: CutawayBasinSpec[];
  pipes?: CutawayPipeSpec[];
}

export interface ProcessArrowSpec {
  id?: string;
  fromXPct: number;
  fromYPct: number;
  toXPct: number;
  toYPct: number;
  curved?: boolean;
  color?: string;
  label?: string;
}

export interface CauseEffectSpec {
  causeLabel: string;
  effectLabel: string;
  xPct?: number;
  yPct?: number;
  accentColor?: string;
}

export interface CalloutLabelSpec {
  id?: string;
  text: string;
  xPct: number;
  yPct: number;
  targetXPct?: number;
  targetYPct?: number;
  bgColor?: string;
  textColor?: string;
}

export interface StepBadgeSpec {
  stepNumber: number;
  stepLabel: string;
}

export interface DiagramOverlaySpec {
  title: string;
  metricLabel: string;
  metricValue: string;
  progressPct?: number; // optional; omitted or qualitative when illustrative
  dataKind?: 'VERIFIED_SOURCE' | 'ILLUSTRATIVE';
  dataSourceNote?: string;
  xPct?: number;
  yPct?: number;
  statusColor?: string;
}

export interface ProcessNodeSpec {
  id: string;
  label: string;
  active?: boolean;
  color?: string;
}

export interface WordCaptionSegmentSpec {
  text: string;
  start_sec?: number;
  end_sec?: number;
  highlight_words?: string[];
  words?: Array<{ word: string; start_sec: number; end_sec: number }>;
  timing_provenance?: 'PROVIDER_SYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED';
}

export interface Explainer2DSceneSpec {
  sceneIndex?: number;
  totalScenes?: number;
  purpose?: string;
  themeKey?: ExplainerThemeKey;
  environmentId?: string;
  compositionPreset?: ExplainerCompositionPreset;
  transitionIn?: ExplainerTransitionKind;
  surfaceStructures?: Array<'GREENHOUSE' | 'CONTROL_SHED' | 'SOLAR_ROOF' | 'FENCE' | 'TREES' | 'TANK_TOWER'>;
  cameraMotion?: 'PAN_X' | 'ZOOM_CUTAWAY' | 'HOLD_STEADY' | 'REVEAL_WIDE';
  cameraPanStartPct?: number; // -12..12
  cameraPanEndPct?: number;
  cutawayZoomScale?: number; // 1.0..1.28
  title?: string;
  titleColor?: string;
  stepBadge?: StepBadgeSpec | null;
  cutaway?: CutawayConfigSpec;
  characters?: ExplainerCharacterSpec[];
  objects?: ExplainerObjectSpec[];
  processNodes?: ProcessNodeSpec[];
  arrows?: ProcessArrowSpec[];
  causeEffect?: CauseEffectSpec | null;
  callouts?: CalloutLabelSpec[];
  diagramOverlay?: DiagramOverlaySpec | null;
  captionSegments?: WordCaptionSegmentSpec[];
  timingProvenance?: 'PROVIDER_SYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED';
}
