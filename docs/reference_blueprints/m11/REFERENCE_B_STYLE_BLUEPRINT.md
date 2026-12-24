# REFERENCE B STYLE BLUEPRINT — `STYLIZED_3D_STORY` (Stylized 3D Storytelling / Explainer)

> **Source Reference**: `target-video/8633628745691.mp4` (`128.48s`, `576×1024`, `9:16`, `30 FPS`, H.264/AAC — inspected read-only).
> **Copyright & Originality Rule**: Extracts ONLY high-level 3D storytelling, shot direction, toon-outline shading, scale-metaphor staging, and diagram cut-in principles. Zero copying of original characters, village layouts, watermarks, or audio.

---

## 1. Visual Grammar & Stylized Toon-Outlined 3D Aesthetics

- **Art Style**: Low-poly / stylized cartoon 3D with clean toon shading and crisp dark silhouette outlines (inverted-hull or edge accent) — intentionally **non-photorealistic**, highly expressive, and lightweight enough to render reliably on **Intel UHD Graphics 730 (16 GB RAM)** at `dpr={1}`.
- **Character Proportions**: Rounded, expressive cartoon proportions with clear silhouette readability at wide, medium, close-up, and extreme close-up distances.
- **Scale Metaphors (`ScaleMetaphorController`)**: Deliberate exaggerated scale (e.g., giant stylized foot/hand/clock/gear towering over a miniature landscape) to make abstract statistics or hypothetical scenarios instantly memorable in the first 3 seconds.
- **2D/3D Infographic Cut-Ins (`DiagramOverlay3D`)**: Clean overhead tablet/slate or floating 3D schematic cut-ins visualizing trajectories, footprints, step counts, or spatial maps directly inside the story flow.

---

## 2. Shot Direction, Lighting & Time-of-Day Progression

- **Shot Variety (Mandatory ≥4–6 Distinct Shot Types per Story)**:
  - `EXTREME_LOW_ANGLE_SCALE` (exaggerated hero/object scale hook)
  - `OVERHEAD_DIAGRAM` (top-down 90° schematic/route view)
  - `ESTABLISHING_WIDE` (full 3D village/city/landscape overview)
  - `MEDIUM_ACTION` (character walking, pointing, holding, reacting)
  - `CLOSE_UP_EMOTION` (dramatic character face reaction)
  - `TRACKING` / `DOLLY_IN` / `DOLLY_OUT` / `ORBIT`
- **Lighting & Atmosphere Presets (`LightingPreset` + `AtmosphereLayer`)**:
  - `DAY` — bright clean daylight sky, soft directional sun, vivid grass/architecture
  - `SUNSET` — warm orange-coral horizon gradient, soft stylized layered clouds, glowing warm firefly/lantern points drifting across the landscape
  - `NIGHT` — deep midnight starry sky, crisp cool moonlight rim + warm key highlight on face
  - `FIRE_LIT` — flickering warm amber point light contrast for dramatic tension
  - `INDOOR` — focused soft overhead lamp + cozy interior fill
- **Typography & Captions (`SubtitleOverlay`)**: Bold white Vietnamese captions with crisp dark outline/shadow + occasional high-contrast red/yellow emphasis headline (`KineticTitle` style) at the upper safe zone.

---

## 3. Target Reusable Systems for M11.2 (12 Modules)

1. `SceneWorld3D` · 2. `CharacterRig` (procedural + optional local `.glb` via `GLTFLoader`) · 3. `CharacterActionController` (`idle`, `walk`, `run`, `sit`, `point`, `hold`, `turn`, `react`) · 4. `EnvironmentPreset` (`day`, `sunset`, `night`, `fire_lit`, `indoor`) · 5. `CameraDirector` · 6. `ShotComposer` · 7. `PropController` · 8. `LightingPreset` · 9. `AtmosphereLayer` · 10. `ScaleMetaphorController` · 11. `DiagramOverlay3D` · 12. `SubtitleOverlay`.
