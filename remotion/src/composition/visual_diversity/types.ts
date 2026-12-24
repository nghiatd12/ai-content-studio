export interface LookDevSpec {
  exposure?: number;
  contrast?: number;
  saturation?: number;
  temperature?: number;
  tint?: number;
  color_grading?: string;
  bloom?: number;
  depth_of_field?: number;
  vignette?: number;
  film_grain?: number;
  ambient_lighting?: number;
  shadows?: number;
  highlights?: number;
}

export interface Layered25DSceneSpec {
  styleKey?: string;
  shotType?: string;
  cameraMotion?: 'DOLLY_IN' | 'DOLLY_OUT' | 'DIAGONAL' | 'TRACKING' | 'WIDE_ESTABLISHING';
  subjectPosition?: 'LEFT_THIRD' | 'CENTER' | 'RIGHT_THIRD';
  environmentName?: string;
  badgeText?: string;
  headline?: string;
  subheadline?: string;
  skyTop?: string;
  skyMid?: string;
  skyHorizon?: string;
  rimLightColor?: string;
  particleKind?: 'LANTERNS' | 'PETALS' | 'DUST_MOTES' | 'NONE';
  approvedKeyframeUrl?: string | null;
}

export interface Premium3DCartoonSceneSpec {
  styleKey?: string;
  shotType?: string;
  cameraMotion?: 'ORBIT' | 'DOLLY_IN' | 'LOW_ANGLE' | 'HIGH_ANGLE';
  subjectPosition?: 'LEFT_THIRD' | 'CENTER' | 'RIGHT_THIRD';
  environmentName?: string;
  badgeText?: string;
  headline?: string;
  subheadline?: string;
  primaryColor?: string;
  secondaryColor?: string;
  skyTop?: string;
  skyBottom?: string;
  approvedKeyframeUrl?: string | null;
}
