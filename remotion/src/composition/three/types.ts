export type ThreeCameraShotType =
  | 'ESTABLISHING_WIDE'
  | 'MEDIUM_SHOT'
  | 'CLOSE_UP'
  | 'EXTREME_CLOSE_UP'
  | 'OVER_THE_SHOULDER'
  | 'TRACKING_SHOT'
  | 'DOLLY_IN'
  | 'DOLLY_OUT'
  | 'ORBIT_SHOT'
  | 'LOW_ANGLE'
  | 'HIGH_ANGLE';

export type ThreeCameraMovement =
  | ThreeCameraShotType
  | 'STATIC'
  | 'PAN_LEFT'
  | 'PAN_RIGHT'
  | 'CRANE_UP'
  | 'ORBIT'
  | 'PARALLAX_DRIFT';

export type ThreeEnvironmentPreset =
  | 'MORNING_APARTMENT_WINDOW'
  | 'OFFICE_DESK_SITTING'
  | 'SKY_STATION_PLATFORM'
  | 'CITY_BOULEVARD_TRACK'
  | 'CYBER_CAFE_TERRACE'
  | 'HOLO_WORKSPACE_OTS'
  | 'DATA_NEXUS_CORE'
  | 'SKYLINE_OVERLOOK_NIGHT'
  | 'FUTURISTIC_CITY'
  | 'SKY_BRIDGE'
  | 'NEON_PLAZA'
  | 'ROOFTOP_SUNSET';

export type ThreeAtmosphereKind =
  | 'CLEAR'
  | 'SOFT_FOG'
  | 'NEON_HAZE'
  | 'SUNSET_GLOW'
  | 'STARLIGHT';

export type ThreeCharacterPose =
  | 'WALK_CYCLE'
  | 'IDLE_BREATHE'
  | 'SIP_COFFEE'
  | 'SIT_LAPTOP_TYPE'
  | 'STAND_UP_STRIDE'
  | 'OPEN_LAPTOP_TYPE'
  | 'OVER_THE_SHOULDER_CODE'
  | 'DEBUG_SOLVE'
  | 'DISCOVER_EUREKA'
  | 'CELEBRATE_STRIDE'
  | 'WALKING'
  | 'CODING'
  | 'LOOKING_UP'
  | 'CELEBRATING'
  | 'COMMUTING';

export type ThreeTransitionKind =
  | 'CAMERA_WHIP'
  | 'OBJECT_PASS'
  | 'DEPTH_DISSOLVE'
  | 'MATCH_CUT'
  | 'FADE'
  | 'WIPE'
  | 'SLIDE_LEFT'
  | 'SLIDE_UP'
  | 'ZOOM_IN'
  | 'CUT';

export interface ThreeCharacterSpec {
  enabled?: boolean;
  name?: string;
  pose?: ThreeCharacterPose;
  mood?: 'FOCUSED' | 'HAPPY' | 'WONDER' | 'EXCITED';
  hoodieColor?: string;
  accentColor?: string;
  hairColor?: string;
  skinTone?: string;
  glasses?: boolean;
  hasBackpack?: boolean;
  hasLaptop?: boolean;
  hasCoffeeCup?: boolean;
  lipSyncEnabled?: boolean;
  startPosition?: [number, number, number];
  endPosition?: [number, number, number];
  scale?: number;
  facing?: 'LEFT' | 'RIGHT' | 'FRONT' | 'BACK_OTS';
}

export interface ThreeCameraSpec {
  shotType?: ThreeCameraShotType;
  movement?: ThreeCameraMovement;
  fov?: number;
  startPos?: [number, number, number];
  endPos?: [number, number, number];
  startLookAt?: [number, number, number];
  endLookAt?: [number, number, number];
  lookAt?: [number, number, number];
  handheldStrength?: number;
  rollDeg?: number;
}

export interface ThreeEnvironmentSpec {
  preset?: ThreeEnvironmentPreset;
  skyTopColor?: string;
  skyMidColor?: string;
  skyHorizonColor?: string;
  groundColor?: string;
  buildingColors?: string[];
  accentColors?: string[];
  fogColor?: string;
  fogDensity?: number;
  atmosphere?: ThreeAtmosphereKind;
  sunOrMoonColor?: string;
  showHoverTrain?: boolean;
  showDrones?: boolean;
  showLightShafts?: boolean;
  showForegroundElements?: boolean;
  showReflections?: boolean;
  particleCount?: number;
  holoCodeLines?: string[];
}

export interface ThreePostProcessingSpec {
  vignetteStrength?: number;
  colorGrade?: 'PAINTED_SUNSET' | 'CYBER_PASTEL' | 'NEON_CINEMA' | 'DAWN_WARM';
  bloomGlowOpacity?: number;
  motionBlurVeil?: number;
}

export interface ThreeSceneSpec {
  actionSummary?: string;
  visualPurpose?: string;
  reviewStatus?: 'PENDING' | 'APPROVED' | 'NEEDS_REVISION';
  transitionStyle?: ThreeTransitionKind;
  showSceneTitle?: boolean;
  titleDurationSec?: number;
  environment?: ThreeEnvironmentSpec;
  camera?: ThreeCameraSpec;
  character?: ThreeCharacterSpec;
  postProcessing?: ThreePostProcessingSpec;
}

export type CaptionPosition = 'TOP' | 'CENTER' | 'LOWER_THIRD' | 'BOTTOM';
export type CaptionFontFamily = 'BE_VIETNAM_PRO' | 'SYSTEM_SANS';
export type CaptionEntryEffect = 'NONE' | 'FADE' | 'SLIDE_UP' | 'POP' | 'TYPEWRITER';

export interface CaptionStyleSpec {
  position?: CaptionPosition;
  font_family?: CaptionFontFamily;
  font_size?: number;
  max_chars_per_line?: number;
  max_lines?: number;
  entry_effect?: CaptionEntryEffect;
}

export interface CaptionWordItem {
  word: string;
  start_sec: number;
  end_sec: number;
  highlight?: boolean;
}

export interface CaptionGroupSpec {
  group_index: number;
  start_sec: number;
  end_sec: number;
  text: string;
  words: CaptionWordItem[];
  line_break_after?: number[];
}

export interface CaptionOverlaySpec {
  enabled: boolean;
  preset?: 'TIKTOK_BOLD_POP' | 'CINEMATIC_CLEAN' | 'NEON_KARAOKE';
  grouping_mode?: 'SEMANTIC_PHRASE' | 'GROUP_1_3_WORDS' | 'SENTENCE';
  highlighted_keywords?: string[];
  style?: CaptionStyleSpec;
  groups: CaptionGroupSpec[];
}
