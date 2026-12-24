# REFERENCE A STYLE BLUEPRINT — `EXPLAINER_2D` (2D Process Explainer)

> **Source Reference**: `target-video/8633629345759.mp4` (`77.30s`, `576×1024`, `9:16`, `30 FPS`, H.264/AAC — inspected read-only).
> **Copyright & Originality Rule**: Extracts ONLY high-level instructional visual grammar, layout ratios, cutaway mechanics, outline weight, and caption readability principles. Zero copying of original characters, farm layout, audio, watermarks, or frames.

---

## 1. Visual Grammar & 3-Band Vertical Composition (`1080 × 1920`)

1. **Upper Band — Sky & Kinetic Callout Zone (`Y: 0% → 40%`)**
   - Clean, uncluttered bright sky backdrop with slow-drifting stylized clouds & warm sun/weather indicator.
   - Hosts bold, outlined **KineticTitle** + **StepNumber** badges at `Y: 12% → 26%` (well inside TikTok/Shorts safe area, zero overlap with surface structures).
2. **Middle Band — Continuous Panning Surface Horizon (`Y: 40% → 62%`)**
   - A wide, reusable 2D world panorama (e.g. greenhouse/facility, solar array, trees, fences, workbenches, pipes entering ground).
   - Instead of jarring unrelated background cuts, the camera smoothly **pans horizontally (`panX`)** or **zooms smoothly into a cutaway chamber (`zoomCutaway`)** as narration advances through process steps.
   - Hosts `AnimatedCharacter2D` performing concrete actions (`WALK`, `POINT`, `INSPECT`, `CARRY`, `OPERATE_VALVE`, `CELEBRATE`) aligned to the spoken step.
3. **Lower Band — Underground / Underwater Cutaway Cross-Section (`Y: 62% → 100%`)**
   - Bold dark ground/crust divider separating surface world from subterranean/aquatic cross-section.
   - Visualizes hidden cause-and-effect mechanics: soil strata, roots, buried pipes, filtration chambers, water basins, aquatic life, algae/oxygen bubbles, biogas/energy storage — updating **visual state** (color, clarity, bubble density, flow speed, plant growth) dynamically across scenes!
   - Hosts ultra-readable **WordHighlightCaption** centered cleanly at `Y: 70% → 78%` over the lower calm cutaway band.

---

## 2. Line, Color & Typography Rules

- **Outlines**: Consistent crisp dark cartoon outlines (`3–5px` scaled at `1080×1920`, `#1B1F2A` / `#241C18`), rounded line joins (`round`), zero noisy photorealistic textures.
- **Palette System**: Bright, educational, high-distinction daylight palette (customizable per domain without breaking harmony):
  - Sky: `#87C8F5` → `#BDE3FC`
  - Surface Foliage / Active Eco: `#67B84A` / `#43A047`
  - Soil / Cutaway Earth: `#7A5A46` (topsoil `#5D4334`, strata accents `#93725C`)
  - Water / Clean Fluid: `#2FA8E0` (turbid/warning state `#6F8F52` → clean optimal `#3CC2F0`)
  - Callout Accent: `#FFD23F` (golden yellow) & `#FF6B35` (vibrant orange)
- **Titles & Callouts**: Bold `Be Vietnam Pro 800`, thick dark outer stroke (`-webkit-text-stroke` / SVG stroke paint-order), subtle drop shadow, dynamic font-size solver preventing horizontal/vertical overflow.
- **Word-Highlight Captions**: Bold white Vietnamese text with thick dark outline (`paint-order: stroke fill`), active spoken word highlighted in bright golden yellow (`#FFD43B`), 3–5 semantic words per phrase, strict provenance (`PROVIDER_SYNCED` / `AUDIO_ANALYSIS_DRAFT` / `USER_EDITED`).

---

## 3. Reusable Component Architecture (12 Data-Driven Components)

1. `ExplainerCanvas` — 1080×1920 camera controller (continuous panX, cutaway zoom, safe area framing).
2. `LayeredEnvironment2D` — sky, clouds, sun, distant hills, panning surface world structures & foliage.
3. `CutawaySection` — multi-layer underground/underwater cross-section (soil, basins, pipes, roots, clarity state, bubbles).
4. `AnimatedCharacter2D` — thick-outlined cartoon guide with articulated limbs & action states.
5. `AnimatedObject2D` — 14 reusable process objects (`FISH_SCHOOL`, `ALGAE_CLUSTER`, `OXYGEN_BUBBLES`, `WATER_PUMP`, `FILTER_MEDIA`, `SOLAR_PANEL`, `BATTERY_BANK`, `BIOGAS_DIGESTER`, `CROP_PLANT`, `STORAGE_TANK`, `SENSOR_GAUGE`, `VALVE_WHEEL`, `WHEELBARROW`, `NUTRIENT_DROP`) driven by dynamic `state` (`IDLE | ACTIVE | GROWING | WARNING | OPTIMAL`).
6. `ProcessArrow` — animated directional flow arrows (straight/curved, dashed flow pulse).
7. `CauseEffectConnector` — visual cause → effect connector linking trigger object to outcome state.
8. `CalloutLabel` — outlined pointer badge naming active cutaway/surface components.
9. `StepNumber` — spring-animated circular step marker (`01`, `02`, ...).
10. `KineticTitle` — upper-sky bold outlined heading with automatic Vietnamese wrapping.
11. `WordHighlightCaption` — lower cutaway word-by-word yellow-highlighted Vietnamese caption.
12. `DiagramOverlay` — animated efficiency gauge / cycle indicator / water-quality meter overlay.
