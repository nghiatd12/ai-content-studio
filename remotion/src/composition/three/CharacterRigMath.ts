export type HandGestureKind = 'RELAXED' | 'OPEN_WAVE' | 'POINT_UP' | 'TYPE_FINGERS' | 'HOLD_MUG' | 'THUMBS_UP';

export interface CharacterJointState {
  torsoLean: number;
  torsoY: number;
  sitBlend: number; // 0 = standing, 1 = seated
  headTilt: number;
  headNodY: number;
  eyebrowLift: number; // -1 focused furrow, 0 neutral, +1 wonder/happy
  gazeX: number;
  gazeY: number;
  // Left arm (back/viewer-left)
  leftShoulder: number;
  leftElbow: number;
  leftHand: HandGestureKind;
  // Right arm (front/viewer-right)
  rightShoulder: number;
  rightElbow: number;
  rightHand: HandGestureKind;
  // Legs
  leftHip: number;
  leftKnee: number;
  rightHip: number;
  rightKnee: number;
}

function easeInOutCubic(t: number): number {
  const c = Math.max(0, Math.min(1, t));
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/**
 * Evaluates continuous, keyframe-interpolated articulated joint angles for a 2D cartoon character
 * in 3D space — ensuring smooth transitions within every scene (zero abrupt pose snaps).
 */
export function evaluateCharacterJoints(
  pose: string,
  actionProgress: number,
  cyclePhase: number,
): CharacterJointState {
  const p = Math.max(0, Math.min(1, actionProgress));
  const breath = Math.sin(cyclePhase * Math.PI * 2);
  const walkSin = Math.sin(cyclePhase * Math.PI * 2);
  const walkCos = Math.cos(cyclePhase * Math.PI * 2);

  // Smooth entry/exit easing curve within scene
  const enter = easeInOutCubic(Math.min(1, p / 0.25));
  const midPeak = Math.sin(easeInOutCubic(p) * Math.PI);

  if (pose === 'SIT_LAPTOP_TYPE' || pose === 'OPEN_LAPTOP_TYPE') {
    // Smoothly settles into seated posture (0.0 -> 0.22), then animates expressive typing hands & head scan!
    const sit = pose === 'SIT_LAPTOP_TYPE' ? lerp(0.25, 1.0, enter) : 0.15;
    const typeTap = Math.sin(cyclePhase * Math.PI * 10);
    return {
      torsoLean: lerp(0.0, 0.06, enter),
      torsoY: sit * 34 + breath * 2.5,
      sitBlend: sit,
      headTilt: Math.sin(cyclePhase * Math.PI * 1.5) * 0.045,
      headNodY: Math.abs(typeTap) * 2.0,
      eyebrowLift: -0.25,
      gazeX: Math.sin(cyclePhase * Math.PI * 1.5) * 3.5,
      gazeY: 4.5,
      leftShoulder: lerp(0.18, 0.42, enter) + typeTap * 0.06,
      leftElbow: lerp(-0.2, -1.05, enter) - typeTap * 0.12,
      leftHand: 'TYPE_FINGERS',
      rightShoulder: lerp(-0.18, -0.42, enter) - typeTap * 0.06,
      rightElbow: lerp(0.2, 1.05, enter) + typeTap * 0.12,
      rightHand: 'TYPE_FINGERS',
      leftHip: -sit * 0.72,
      leftKnee: sit * 0.85,
      rightHip: -sit * 0.65,
      rightKnee: sit * 0.8,
    };
  }

  if (pose === 'STAND_UP_STRIDE') {
    // Smooth continuous transition: seated/rising (0..0.28) -> standing confident stride with thumbs-up/wave!
    const standT = easeInOutCubic(Math.min(1, p / 0.3));
    const strideAmt = easeInOutCubic(Math.max(0, (p - 0.25) / 0.25));
    const waveLift = midPeak;
    return {
      torsoLean: lerp(0.08, 0.04, standT),
      torsoY: (1 - standT) * 28 + breath * 2.5,
      sitBlend: 1 - standT,
      headTilt: Math.sin(cyclePhase * Math.PI * 2) * 0.04,
      headNodY: 0,
      eyebrowLift: 0.45,
      gazeX: Math.sin(cyclePhase * Math.PI) * 3.5,
      gazeY: -1,
      leftShoulder: -walkSin * 0.38 * strideAmt + 0.14,
      leftElbow: -0.22 * strideAmt,
      leftHand: 'RELAXED',
      rightShoulder: lerp(-0.2, -1.55, waveLift * 0.75),
      rightElbow: lerp(0.15, -0.55, waveLift),
      rightHand: waveLift > 0.35 ? 'THUMBS_UP' : 'OPEN_WAVE',
      leftHip: walkSin * 0.32 * strideAmt - (1 - standT) * 0.55,
      leftKnee: Math.max(0, walkCos) * 0.35 * strideAmt + (1 - standT) * 0.68,
      rightHip: -walkSin * 0.32 * strideAmt - (1 - standT) * 0.5,
      rightKnee: Math.max(0, -walkCos) * 0.35 * strideAmt + (1 - standT) * 0.65,
    };
  }

  if (pose === 'SIP_COFFEE') {
    // Smooth keyframe arc: raise mug (0.15..0.45), pause & sip warmly (0.45..0.7), lower smoothly (0.7..1.0)
    const lift = easeInOutCubic(Math.min(1, Math.max(0, p / 0.35))) * (1 - easeInOutCubic(Math.max(0, (p - 0.72) / 0.28)));
    return {
      torsoLean: -0.02 * lift,
      torsoY: 16 + breath * 2.5,
      sitBlend: 0.45,
      headTilt: -0.04 * lift + Math.sin(cyclePhase * Math.PI) * 0.03,
      headNodY: 2 * lift,
      eyebrowLift: 0.35 * lift,
      gazeX: 2,
      gazeY: 1,
      leftShoulder: 0.18,
      leftElbow: -0.32,
      leftHand: 'RELAXED',
      rightShoulder: lerp(-0.28, -1.15, lift),
      rightElbow: lerp(0.15, -0.78, lift),
      rightHand: 'HOLD_MUG',
      leftHip: -0.35,
      leftKnee: 0.4,
      rightHip: -0.3,
      rightKnee: 0.35,
    };
  }

  if (pose === 'DEBUG_SOLVE' || pose === 'DISCOVER_EUREKA') {
    // Keyframed emotional beat: focused chin/analysis (0..0.45) -> eureka arm raise & pointing gesture (0.45..1.0)!
    const eurekaT = easeInOutCubic(Math.max(0, Math.min(1, (p - 0.32) / 0.32)));
    return {
      torsoLean: lerp(0.06, -0.02, eurekaT),
      torsoY: breath * 3.0,
      sitBlend: 0,
      headTilt: lerp(0.07, -0.08, eurekaT),
      headNodY: -4 * eurekaT,
      eyebrowLift: lerp(-0.55, 0.85, eurekaT),
      gazeX: lerp(2, 6, eurekaT),
      gazeY: lerp(2, -4, eurekaT),
      leftShoulder: lerp(0.24, 0.36, eurekaT),
      leftElbow: lerp(-0.65, -0.3, eurekaT),
      leftHand: 'RELAXED',
      rightShoulder: lerp(-0.45, -2.05, eurekaT) + Math.sin(cyclePhase * Math.PI * 2) * 0.06,
      rightElbow: lerp(0.55, -0.25, eurekaT),
      rightHand: eurekaT > 0.4 ? 'POINT_UP' : 'OPEN_WAVE',
      leftHip: 0.04,
      leftKnee: 0.05,
      rightHip: -0.06,
      rightKnee: 0.05,
    };
  }

  if (pose === 'CELEBRATE_STRIDE' || pose === 'CELEBRATING') {
    const pump = Math.sin(cyclePhase * Math.PI * 4) * 0.16;
    const raise = easeInOutCubic(Math.min(1, p / 0.25));
    return {
      torsoLean: -0.02,
      torsoY: breath * 3.5,
      sitBlend: 0,
      headTilt: Math.sin(cyclePhase * Math.PI * 2) * 0.05,
      headNodY: -3 * raise,
      eyebrowLift: 0.75,
      gazeX: 0,
      gazeY: -2,
      leftShoulder: lerp(0.2, 2.35, raise) + pump,
      leftElbow: lerp(-0.15, 0.28, raise),
      leftHand: 'OPEN_WAVE',
      rightShoulder: lerp(-0.2, -2.35, raise) - pump,
      rightElbow: lerp(0.15, -0.28, raise),
      rightHand: 'OPEN_WAVE',
      leftHip: 0.06,
      leftKnee: 0.04,
      rightHip: -0.06,
      rightKnee: 0.04,
    };
  }

  if (pose === 'IDLE_BREATHE' || pose === 'LOOKING_UP') {
    // Expressive morning idle: gentle head turn looking out window + casual welcoming wave
    const lookSweep = Math.sin(p * Math.PI * 1.4);
    const wave = easeInOutCubic(Math.max(0, Math.min(1, (p - 0.35) / 0.25))) * (1 - easeInOutCubic(Math.max(0, (p - 0.75) / 0.25)));
    return {
      torsoLean: lookSweep * 0.025,
      torsoY: breath * 3.2,
      sitBlend: 0,
      headTilt: lookSweep * 0.07,
      headNodY: breath * 1.6,
      eyebrowLift: 0.25,
      gazeX: lookSweep * 5.5,
      gazeY: -1.5,
      leftShoulder: 0.14 + breath * 0.04,
      leftElbow: -0.18,
      leftHand: 'RELAXED',
      rightShoulder: lerp(-0.14, -1.75, wave) + Math.sin(cyclePhase * Math.PI * 6) * 0.12 * wave,
      rightElbow: lerp(0.18, -0.45, wave),
      rightHand: wave > 0.3 ? 'OPEN_WAVE' : 'RELAXED',
      leftHip: 0.03,
      leftKnee: 0.03,
      rightHip: -0.03,
      rightKnee: 0.03,
    };
  }

  // Default: WALK_CYCLE (smooth articulated stride + counter-swinging 2-segment arms)
  return {
    torsoLean: 0.055 + Math.abs(walkSin) * 0.015,
    torsoY: breath * 2.5,
    sitBlend: 0,
    headTilt: Math.sin(cyclePhase * Math.PI * 2) * 0.038,
    headNodY: Math.abs(walkSin) * 2.2,
    eyebrowLift: 0.15,
    gazeX: Math.sin(cyclePhase * Math.PI) * 3.2,
    gazeY: 0,
    leftShoulder: -walkSin * 0.42 + 0.12,
    leftElbow: -Math.max(0, -walkSin) * 0.45 - 0.12,
    leftHand: 'RELAXED',
    rightShoulder: walkSin * 0.42 - 0.12,
    rightElbow: Math.max(0, walkSin) * 0.45 + 0.12,
    rightHand: 'RELAXED',
    leftHip: walkSin * 0.34,
    leftKnee: Math.max(0, walkCos) * 0.42,
    rightHip: -walkSin * 0.34,
    rightKnee: Math.max(0, -walkCos) * 0.42,
  };
}
