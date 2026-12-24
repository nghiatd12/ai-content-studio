import React, { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { evaluateCharacterJoints, type HandGestureKind } from './CharacterRigMath';
import type { ThreeCharacterSpec } from './types';

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function drawHandGesture(
  ctx: CanvasRenderingContext2D,
  gesture: HandGestureKind,
  skinTone: string,
  ink: string,
  hasCoffee: boolean,
  qPhase: number,
  totalRotation: number,
) {
  ctx.fillStyle = skinTone;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 8.5;

  if (gesture === 'POINT_UP') {
    // Palm + extended index finger pointing
    ctx.beginPath();
    ctx.arc(0, 0, 17, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    drawRoundedRect(ctx, -6, 10, 12, 24, 6);
    ctx.fill();
    ctx.stroke();
    return;
  }

  if (gesture === 'THUMBS_UP') {
    ctx.beginPath();
    ctx.arc(0, 0, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    drawRoundedRect(ctx, 10, -14, 18, 12, 5);
    ctx.fill();
    ctx.stroke();
    return;
  }

  if (gesture === 'OPEN_WAVE') {
    ctx.beginPath();
    ctx.arc(0, 0, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // 3 lively splayed cartoon fingers
    [-10, 0, 10].forEach((fx) => {
      drawRoundedRect(ctx, fx - 4, 12, 8, 16, 4);
      ctx.fill();
      ctx.stroke();
    });
    return;
  }

  // Standard palm (RELAXED / TYPE_FINGERS / HOLD_MUG)
  ctx.beginPath();
  ctx.arc(0, 0, 19, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  if (gesture === 'HOLD_MUG' && hasCoffee) {
    ctx.save();
    ctx.rotate(-totalRotation); // Keep steaming cup upright!
    ctx.fillStyle = '#F3F5F8';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 7;
    drawRoundedRect(ctx, -20, -28, 40, 46, 9);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#FFB86C';
    ctx.fillRect(-16, -12, 32, 16);
    ctx.strokeStyle = 'rgba(255,240,210,0.78)';
    ctx.lineWidth = 4;
    const sw = Math.sin(qPhase * Math.PI * 4) * 5;
    ctx.beginPath();
    ctx.moveTo(-6, -36);
    ctx.quadraticCurveTo(-12 + sw, -50, -4, -64);
    ctx.moveTo(8, -36);
    ctx.quadraticCurveTo(14 - sw, -52, 6, -66);
    ctx.stroke();
    ctx.restore();
  }
}

function normalizePose(pose?: string): string {
  switch (pose) {
    case 'WALKING':
    case 'COMMUTING':
      return 'WALK_CYCLE';
    case 'CODING':
      return 'SIT_LAPTOP_TYPE';
    case 'LOOKING_UP':
      return 'IDLE_BREATHE';
    case 'CELEBRATING':
      return 'CELEBRATE_STRIDE';
    default:
      return pose || 'WALK_CYCLE';
  }
}

/**
 * AnimatedCharacter (Upgraded M10.2 Keyframe-Blended Articulated 2D-in-3D Character Rig).
 * Supports smooth continuous joint interpolation: 2-segment arms with elbow bend & hand gestures,
 * 2-segment legs with sitting/standing blend, eyebrows, natural eye blinks, head movement & lip-sync.
 */
export const AnimatedCharacter: React.FC<{
  spec: ThreeCharacterSpec;
  worldPosition: [number, number, number];
  bobY?: number;
  tiltZ?: number;
  walkPhase?: number;
  actionProgress?: number;
  mouthOpenLevel?: number;
}> = ({
  spec,
  worldPosition,
  bobY = 0,
  tiltZ = 0,
  walkPhase = 0,
  actionProgress = 0,
  mouthOpenLevel = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pose = normalizePose(spec.pose);
  const mood = spec.mood ?? 'HAPPY';
  const hoodieColor = spec.hoodieColor ?? '#8B7CFF';
  const accentColor = spec.accentColor ?? '#55B8C8';
  const hairColor = spec.hairColor ?? '#1C2236';
  const skinTone = spec.skinTone ?? '#F7C9A4';
  const hasGlasses = spec.glasses ?? true;
  const hasBackpack = spec.hasBackpack ?? true;
  const hasLaptop =
    spec.hasLaptop ?? (pose === 'OPEN_LAPTOP_TYPE' || pose === 'SIT_LAPTOP_TYPE' || pose === 'OVER_THE_SHOULDER_CODE');
  const hasCoffee = spec.hasCoffeeCup ?? pose === 'SIP_COFFEE';
  const scale = spec.scale ?? 1.0;
  const isBackView = pose === 'OVER_THE_SHOULDER_CODE' || spec.facing === 'BACK_OTS';
  const flipX = !isBackView && spec.facing === 'LEFT' ? -1 : 1;

  const blinkCycle = frame % Math.round(fps * 3.1);
  const isBlinking =
    blinkCycle >= Math.round(fps * 2.96) && blinkCycle <= Math.round(fps * 3.06);

  const qPhase = Math.round(walkPhase * 16) / 16;
  const qAction = Math.round(actionProgress * 24) / 24;
  const qMouth = Math.round(mouthOpenLevel * 4) / 4;

  const texture = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 560;
    canvas.height = 720;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const ink = '#141726';
      const cx = 280;
      const joints = evaluateCharacterJoints(pose, qAction, qPhase);

      // Ground contact shadow
      ctx.fillStyle = 'rgba(8, 12, 26, 0.34)';
      ctx.beginPath();
      ctx.ellipse(cx, 682, isBackView ? 128 : 104, 22, 0, 0, Math.PI * 2);
      ctx.fill();

      // ==================== OVER-THE-SHOULDER BACK VIEW ====================
      if (isBackView) {
        const breathe = Math.sin(qPhase * Math.PI * 2) * 3.2;
        const typeBounce = Math.sin(qPhase * Math.PI * 10) * 6;
        ctx.fillStyle = hoodieColor;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 11;
        drawRoundedRect(ctx, cx - 108, 300 + breathe, 216, 260, 56);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = '#7364E8';
        ctx.beginPath();
        ctx.moveTo(cx - 72, 294 + breathe);
        ctx.quadraticCurveTo(cx, 355 + breathe, cx + 72, 294 + breathe);
        ctx.quadraticCurveTo(cx + 55, 266 + breathe, cx, 272 + breathe);
        ctx.quadraticCurveTo(cx - 55, 266 + breathe, cx - 72, 294 + breathe);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();

        if (hasBackpack) {
          ctx.fillStyle = '#232C46';
          drawRoundedRect(ctx, cx - 78, 358 + breathe, 156, 178, 34);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = accentColor;
          drawRoundedRect(ctx, cx - 44, 396 + breathe, 88, 22, 10);
          ctx.fill();
          ctx.fillStyle = 'rgba(255,255,255,0.14)';
          drawRoundedRect(ctx, cx - 54, 434 + breathe, 108, 72, 16);
          ctx.fill();
        }

        // Animated typing forearms
        ctx.fillStyle = hoodieColor;
        drawRoundedRect(ctx, cx - 142, 378 + typeBounce, 46, 130, 22);
        ctx.fill();
        ctx.stroke();
        drawRoundedRect(ctx, cx + 96, 378 - typeBounce, 46, 130, 22);
        ctx.fill();
        ctx.stroke();

        ctx.save();
        ctx.translate(cx - 6, 198 + breathe * 0.8);
        ctx.rotate(Math.sin(qPhase * Math.PI * 2) * 0.035);
        ctx.fillStyle = hairColor;
        ctx.beginPath();
        ctx.arc(0, 0, 88, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.strokeStyle = accentColor;
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.arc(0, 0, 83, -0.8, 0.9);
        ctx.stroke();
        ctx.strokeStyle = '#2B344F';
        ctx.lineWidth = 14;
        ctx.beginPath();
        ctx.arc(0, -10, 96, Math.PI * 1.04, Math.PI * 1.96);
        ctx.stroke();
        ctx.fillStyle = accentColor;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 9;
        drawRoundedRect(ctx, -104, -22, 28, 58, 12);
        ctx.fill();
        ctx.stroke();
        drawRoundedRect(ctx, 76, -22, 28, 58, 12);
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      } else {
        // ==================== CONTINUOUS ARTICULATED 2D RIG ====================
        const isTyping = pose === 'SIT_LAPTOP_TYPE' || pose === 'OPEN_LAPTOP_TYPE';
        const isSipping = pose === 'SIP_COFFEE';
        const isDiscover = pose === 'DISCOVER_EUREKA' || pose === 'DEBUG_SOLVE';
        const isCelebrate = pose === 'CELEBRATE_STRIDE';
        const ty = joints.torsoY;

        // Backpack behind shoulder
        if (hasBackpack && joints.sitBlend < 0.85) {
          ctx.save();
          ctx.translate(cx, 360 + ty);
          ctx.rotate(joints.torsoLean);
          ctx.fillStyle = '#242E4B';
          ctx.strokeStyle = ink;
          ctx.lineWidth = 10;
          drawRoundedRect(ctx, -112, -52, 60, 146, 24);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = accentColor;
          drawRoundedRect(ctx, -102, -22, 32, 46, 10);
          ctx.fill();
          ctx.restore();
        }

        // Articulated 2-segment legs (supports natural walking AND smooth sitting/standing bend!)
        const drawLeg = (hipX: number, hipAngle: number, kneeAngle: number, shade: string) => {
          ctx.save();
          ctx.translate(hipX, 492 + ty * 0.7);
          ctx.rotate(hipAngle);
          ctx.fillStyle = shade;
          ctx.strokeStyle = ink;
          ctx.lineWidth = 10;
          drawRoundedRect(ctx, -22, 0, 44, 78, 18);
          ctx.fill();
          ctx.stroke();
          ctx.translate(0, 68);
          ctx.rotate(kneeAngle);
          drawRoundedRect(ctx, -20, 0, 40, 72, 16);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = '#F3F5F8';
          drawRoundedRect(ctx, -26, 60, 74, 34, 14);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = accentColor;
          ctx.fillRect(-18, 82, 58, 8);
          ctx.restore();
        };

        drawLeg(cx - 28, joints.leftHip, joints.leftKnee, '#222A42');
        drawLeg(cx + 28, joints.rightHip, joints.rightKnee, '#2E3A5A');

        // Helper for articulated 2-segment arm (upper arm + elbow + forearm + expressive hand gesture)
        const drawArm = (
          sx: number,
          sy: number,
          shoulderAngle: number,
          elbowAngle: number,
          gesture: HandGestureKind,
        ) => {
          ctx.save();
          ctx.translate(sx, sy);
          ctx.rotate(shoulderAngle);
          ctx.fillStyle = hoodieColor;
          ctx.strokeStyle = ink;
          ctx.lineWidth = 9.5;
          drawRoundedRect(ctx, -20, 0, 40, 72, 19);
          ctx.fill();
          ctx.stroke();
          // Elbow pivot
          ctx.translate(0, 62);
          ctx.rotate(elbowAngle);
          drawRoundedRect(ctx, -18, 0, 36, 66, 17);
          ctx.fill();
          ctx.stroke();
          // Wrist -> Hand Gesture
          ctx.translate(0, 68);
          drawHandGesture(ctx, gesture, skinTone, ink, hasCoffee, qPhase, shoulderAngle + elbowAngle);
          ctx.restore();
        };

        // Back (Left) Arm
        drawArm(cx - 72, 336 + ty, joints.leftShoulder, joints.leftElbow, joints.leftHand);

        // Torso / Hoodie
        ctx.save();
        ctx.translate(cx, 396 + ty);
        ctx.rotate(joints.torsoLean);
        ctx.fillStyle = hoodieColor;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 11;
        drawRoundedRect(ctx, -78, -94, 156, 206, 48);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = 'rgba(255,255,255,0.16)';
        drawRoundedRect(ctx, -62, -78, 52, 168, 24);
        ctx.fill();
        ctx.fillStyle = 'rgba(15,18,34,0.22)';
        drawRoundedRect(ctx, -50, 26, 100, 52, 18);
        ctx.fill();

        const stringSway = Math.sin(qPhase * Math.PI * 2) * 6;
        ctx.strokeStyle = '#F3F5F8';
        ctx.lineWidth = 6;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(-16, -80);
        ctx.quadraticCurveTo(-20 + stringSway, -46, -18 + stringSway, -20);
        ctx.moveTo(16, -80);
        ctx.quadraticCurveTo(20 + stringSway, -46, 18 + stringSway, -20);
        ctx.stroke();

        ctx.fillStyle = '#F3F5F8';
        ctx.font = '700 28px monospace';
        ctx.textAlign = 'center';
        ctx.fillText('</>', 0, 14);
        ctx.restore();

        // Front (Right) Arm
        drawArm(cx + 72, 336 + ty, joints.rightShoulder, joints.rightElbow, joints.rightHand);

        // Glowing interactive laptop when sitting/typing
        if (hasLaptop) {
          ctx.save();
          ctx.translate(cx, 456 + ty);
          ctx.fillStyle = '#192030';
          ctx.strokeStyle = ink;
          ctx.lineWidth = 8;
          drawRoundedRect(ctx, -72, -44, 144, 84, 12);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = accentColor;
          ctx.beginPath();
          ctx.arc(0, -2, 13, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = 'rgba(85, 184, 200, 0.22)';
          ctx.beginPath();
          ctx.arc(0, -2, 24 + Math.sin(qPhase * Math.PI * 4) * 3, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }

        // Neck
        ctx.fillStyle = skinTone;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 9;
        drawRoundedRect(ctx, cx - 20, 268 + ty, 40, 42, 12);
        ctx.fill();
        ctx.stroke();

        // Head with keyframed tilt, nod, eyebrows, gaze & lip-sync
        ctx.save();
        ctx.translate(cx, 198 + ty + joints.headNodY);
        ctx.rotate(joints.headTilt);

        // Headphones arch
        ctx.strokeStyle = '#2B334B';
        ctx.lineWidth = 14;
        ctx.beginPath();
        ctx.arc(0, -10, 92, Math.PI * 1.04, Math.PI * 1.96);
        ctx.stroke();

        // Face
        ctx.fillStyle = skinTone;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 11;
        ctx.beginPath();
        ctx.arc(0, 0, 82, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        if (isTyping || isDiscover) {
          ctx.fillStyle = 'rgba(85, 184, 200, 0.14)';
          ctx.beginPath();
          ctx.arc(0, 18, 66, 0, Math.PI);
          ctx.fill();
        }

        ctx.fillStyle = 'rgba(255, 126, 146, 0.28)';
        ctx.beginPath();
        ctx.ellipse(-42, 18, 15, 9, 0, 0, Math.PI * 2);
        ctx.ellipse(42, 18, 15, 9, 0, 0, Math.PI * 2);
        ctx.fill();

        // Hair
        ctx.fillStyle = hairColor;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 10;
        ctx.beginPath();
        ctx.arc(0, -16, 84, Math.PI * 0.95, Math.PI * 2.05);
        ctx.quadraticCurveTo(56, -26, 22, -46);
        ctx.quadraticCurveTo(-18, -12, -78, -28);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();

        // Headphone earcups
        ctx.fillStyle = accentColor;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 9;
        drawRoundedRect(ctx, -96, -20, 26, 56, 12);
        ctx.fill();
        ctx.stroke();
        drawRoundedRect(ctx, 70, -20, 26, 56, 12);
        ctx.fill();
        ctx.stroke();

        // Expressive Eyebrows (subtle focus furrow vs joyful lift!)
        const browY = -24 - joints.eyebrowLift * 5;
        const browTilt = joints.eyebrowLift < -0.2 ? 4 : -2;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 5.5;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(-44, browY);
        ctx.lineTo(-16, browY + browTilt);
        ctx.moveTo(44, browY);
        ctx.lineTo(16, browY + browTilt);
        ctx.stroke();

        // Eyes (blink or happy coffee squint)
        const sipSquint = isSipping && qAction > 0.32 && qAction < 0.72;
        ctx.fillStyle = ink;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 7;
        if (isBlinking || sipSquint) {
          ctx.beginPath();
          if (sipSquint) {
            ctx.arc(-29, 4, 12, Math.PI * 1.1, Math.PI * 1.9);
            ctx.moveTo(17, 4);
            ctx.arc(29, 4, 12, Math.PI * 1.1, Math.PI * 1.9);
          } else {
            ctx.moveTo(-40, 2);
            ctx.lineTo(-18, 2);
            ctx.moveTo(18, 2);
            ctx.lineTo(40, 2);
          }
          ctx.stroke();
        } else {
          const eyeR = isDiscover ? 11 : 9.5;
          ctx.beginPath();
          ctx.arc(-29 + joints.gazeX, joints.gazeY, eyeR, 0, Math.PI * 2);
          ctx.arc(29 + joints.gazeX, joints.gazeY, eyeR, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = '#FFFFFF';
          ctx.beginPath();
          ctx.arc(-26 + joints.gazeX, joints.gazeY - 3, 3.5, 0, Math.PI * 2);
          ctx.arc(32 + joints.gazeX, joints.gazeY - 3, 3.5, 0, Math.PI * 2);
          ctx.fill();
        }

        // Glasses
        if (hasGlasses) {
          ctx.strokeStyle = '#1B2028';
          ctx.lineWidth = 6;
          ctx.fillStyle = isTyping || isDiscover ? 'rgba(85, 184, 200, 0.24)' : 'rgba(85, 184, 200, 0.13)';
          drawRoundedRect(ctx, -56, -18, 48, 36, 10);
          ctx.fill();
          ctx.stroke();
          drawRoundedRect(ctx, 8, -18, 48, 36, 10);
          ctx.fill();
          ctx.stroke();
          ctx.beginPath();
          ctx.moveTo(-8, -2);
          ctx.lineTo(8, -2);
          ctx.stroke();
        }

        // Natural lip-sync & expressive mouth
        ctx.strokeStyle = ink;
        ctx.lineWidth = 6.5;
        ctx.lineCap = 'round';
        ctx.beginPath();
        if (qMouth >= 0.4 && !isSipping) {
          const openH = 6 + qMouth * 7;
          ctx.fillStyle = '#C94A65';
          ctx.moveTo(-16, 30);
          ctx.quadraticCurveTo(0, 28, 16, 30);
          ctx.quadraticCurveTo(13, 30 + openH * 1.45, 0, 30 + openH * 1.45);
          ctx.quadraticCurveTo(-13, 30 + openH * 1.45, -16, 30);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
        } else if (mood === 'EXCITED' || isCelebrate) {
          ctx.fillStyle = '#C94A65';
          ctx.arc(0, 27, 17, 0, Math.PI);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
        } else if (mood === 'WONDER' || (isDiscover && qAction > 0.45)) {
          ctx.fillStyle = '#C94A65';
          ctx.ellipse(0, 34, 11, 7.5, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        } else if (mood === 'FOCUSED' || isTyping) {
          ctx.moveTo(-12, 33);
          ctx.quadraticCurveTo(0, 37, 14, 31);
          ctx.stroke();
        } else {
          ctx.arc(0, 25, 16, 0.18 * Math.PI, 0.82 * Math.PI);
          ctx.stroke();
        }

        ctx.restore();
      }
    }

    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  }, [
    pose,
    mood,
    hoodieColor,
    accentColor,
    hairColor,
    skinTone,
    hasGlasses,
    hasBackpack,
    hasLaptop,
    hasCoffee,
    isBackView,
    isBlinking,
    qPhase,
    qAction,
    qMouth,
  ]);

  useEffect(() => {
    return () => {
      texture.dispose();
    };
  }, [texture]);

  const planeW = 2.15 * scale;
  const planeH = 2.78 * scale;

  return (
    <group
      position={[worldPosition[0], worldPosition[1] + bobY, worldPosition[2]]}
      rotation={[0, 0, tiltZ]}
    >
      <mesh position={[0, planeH * 0.5, 0]} scale={[flipX, 1, 1]}>
        <planeGeometry args={[planeW, planeH]} />
        <meshBasicMaterial
          map={texture}
          transparent
          alphaTest={0.08}
          side={THREE.DoubleSide}
          toneMapped={false}
        />
      </mesh>
    </group>
  );
};
