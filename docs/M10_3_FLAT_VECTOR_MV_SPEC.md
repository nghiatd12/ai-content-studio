# M10.3 — FLAT_VECTOR_MUSIC_VIDEO Engine Specification

## 1. Objective & Scope
Extend AI Content Studio (preserving 100% of M0–M10.2 workflows: Knowledge Studio, Video Reference Lab, Creative Knowledge Base, Storyboard/Visual Studio, Google Flow Bridge, Free-Only Audio, Three.js 2D-in-3D, and Narration) with a dedicated, independent production mode:

**`FLAT_VECTOR_MUSIC_VIDEO`** — a reusable, lyric-driven flat 2D vector + bold kinetic typography music video production engine capable of rendering both **Horizontal (`1920×1080 @ 30 FPS`)** and **Vertical (`1080×1920 @ 30 FPS`)** adaptive compositions locally on Windows (Intel UHD Graphics 730, 16 GB RAM, zero paid API billing).

## 2. Requirements
1. **Reference Analysis Artifacts (High-Level Principles Only)**:
   - Publish `REFERENCE_STYLE_BLUEPRINT.md`, `REFERENCE_VISUAL_RULES.json`, `REFERENCE_MOTION_RULES.json`, and `REFERENCE_TYPOGRAPHY_RULES.json` under `docs/reference_blueprints/flat_vector_mv/`.
   - Never copy original lyrics, artwork, character designs, train designs, branding, or video frames.
2. **Independent Production Mode**:
   - Add `FLAT_VECTOR_MUSIC_VIDEO` to `ProductionModeLiteral` and `FLAT_VECTOR_MV` scene renderer without touching `CINEMATIC_AI`, `MOTION_GRAPHICS`, `REAL_FOOTAGE`, or `NARRATION` flows.
3. **14 Reusable Flat Vector SVG Components**:
   - `AnimatedTrain`, `TrainStation`, `RailwayTrack`, `CityBuildings`, `Moon`, `Stars`, `Clouds`, `Flowers`, `Smartphone`, `Computer`, `Vehicles`, `Characters`, `DecorativeShapes`, `AnimatedObjects`.
   - Configurable props: `position`, `scale`, `rotation`, `color`, `duration`, `movement`, `direction`, `entrance`, `exit`, `depthLayer`.
4. **8-Palette Flat Color System**:
   - `NAVY`, `ROYAL_BLUE`, `YELLOW`, `CORAL_RED`, `CYAN`, `MINT_GREEN`, `PURPLE`, `ORANGE`.
   - Solid bold flat color-blocking changing dynamically across music sections (Intro / Verse / Pre-Chorus / Chorus / Bridge / Outro) with automatic high-contrast typography colors.
5. **11 Kinetic Typography Components**:
   - `WordReveal`, `CharacterReveal`, `LineReveal`, `ScaleIn`, `SlideIn`, `RotateIn`, `PopAnimation`, `TextHighlight`, `KaraokeText`, `WordByWordHighlight`, `DynamicTextComposition`.
   - Large Vietnamese Unicode typography (`Be Vietnam Pro`), occupying 30–65% of the frame where appropriate, dynamic sizing & safe margins, zero clipping, zero malformed diacritics.
6. **Music & Lyrics Timeline + Honest Provenance**:
   - Integrates with existing Music Studio & FFprobe + Librosa DSP beat markers (`PROVIDER_SYNCED`, `AUDIO_ANALYSIS_DRAFT`, `USER_EDITED`). Never fabricates exact word timings from BPM alone; never uses TTS to emulate singing.
7. **9 Adaptive Scene Layouts & 8 Graphic Transitions**:
   - Adaptive composition for `1920×1080` (16:9) AND `1080×1920` (9:16) — never cropping one aspect ratio into another.
   - Zero-black-border full-bleed graphic transitions: `OBJECT_SWEEP`, `HORIZONTAL_WIPE`, `VERTICAL_WIPE`, `SHAPE_CIRCLE_EXPAND`, `MASK_REVEAL`, `TYPOGRAPHY_ZOOM`, `MATCH_MOVEMENT`, `COLOR_TRANSFORM`.
8. **Style Memory Integration**:
   - Save and retrieve flat vector style presets (color presets, typography presets, asset collections, animation presets, scene templates, transition presets, music sync settings) in Creative Memory (`style_blueprints` JSON + Markdown).
9. **Dedicated Vietnamese UI (`Studio MV Hoạt Hình`)**:
   - Integrated cleanly as a tab in `GenerationCenterPage` following Obsidian Suite tokens, providing all 8 sections: Studio MV hoạt hình, Thư viện hình minh họa, Trình chỉnh sửa lời bài hát, Trình chỉnh sửa timeline, Trình thiết kế chữ, Trình chỉnh sửa phân cảnh, Xem trước hoạt họa (`16:9` & `9:16` live preview), and Xuất video.
10. **Hardware Optimization (Intel UHD 730 · 16 GB RAM)**:
    - Pure lightweight SVG + CSS + Remotion (zero Three.js WebGL overhead in this mode), low-res preview first, sequential rendering (`1920×1080` then `1080×1920`).

## 3. Acceptance Criteria
- All 4 reference blueprint/rule files published with zero copyrighted asset copying.
- All 14 SVG components, 11 kinetic typography components, 8 graphic transitions, and 9 adaptive layouts compile cleanly (`tsc --noEmit`).
- Automated backend tests cover catalog, composition generation, Creative Memory preset save/retrieve, and real MP4 render.
- Original 72-second test music video (*"Hành trình sáng tạo trong thành phố tương lai"*) renders cleanly in BOTH **`1920×1080 @ 30 FPS`** and **`1080×1920 @ 30 FPS`**, visually frame-verified with zero broken Vietnamese text, zero clipping, and zero regressions across M0–M10.2.
