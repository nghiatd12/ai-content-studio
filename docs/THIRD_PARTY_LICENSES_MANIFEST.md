# Third-Party Open-Source Repositories, Dependencies & License Manifest

This manifest documents every open-source repository audited for the **M10 Antigravity AI Filmmaking Pipeline**, along with verified runtime dependencies, license terms, compatibility notes, and attribution obligations.

> **Copyright & Originality Rule:** Reference videos, third-party reference frames, copyrighted music, and creator assets are NEVER copied into AI Content Studio production outputs without legal rights. Only general filmmaking architecture, high-level techniques, and open-licensed code methodologies are adapted.

## 1. Audited Open-Source Repositories (Skills & Methodologies)

| Repository | URL | Classification | License | Platform / Antigravity Compatibility | Decision & Usage in AI Content Studio |
|---|---|---|---|---|---|
| **Claude Animated Shorts** (`mromidev/claude-animated-shorts`) | https://github.com/mromidev/claude-animated-shorts | Agent Skill + Reference Project Template (`Three.js` + `Remotion`) | **MIT License** (code & docs); bundled reference frames marked *"for style study only"* | Authored for Claude Code (`~/.claude/skills/`); methodology fully adaptable to Antigravity + Windows Node/Python/FFmpeg | **Methodology Adapted (Not Cloned)**: Adapted 2D-character-in-3D-world architecture, painted environment lighting, camera gliding, audio ducking, and frame QA into native TypeScript components under `remotion/src/composition/three/`. Zero third-party reference frames bundled. |
| **Three.js Skills** (`CloudAI-X/threejs-skills`) | https://github.com/CloudAI-X/threejs-skills | Agent Skill Collection (12 markdown skills targeting `three@0.188`, R3F 9.8) | **MIT License** (Copyright © 2026 CloudAI-X) | Authored for Claude Code skills; API guidance adapted to our installed React 18 + `three@0.172` + `@react-three/fiber@8.17.10` | **Patterns Adapted**: Applied modern Three.js camera, lighting, geometry disposal, and WebGL performance practices tuned for Intel UHD Graphics 730 (avoiding deprecated r160 APIs and avoiding R3F v9 React 19 peer conflict). |
| **Watch — Video Analysis** (`bradautomates/claude-video`) | https://github.com/bradautomates/claude-video | Agent Skill / CLI helper for video frame + transcript extraction | **MIT License** (Copyright © 2026 Bradley Bonanno) | Cross-platform skill (FFmpeg + optional WhisperX/Groq/Gemini); compatible as optional external agent tool | **Optional / Not Bundled as Hard Dependency**: AI Content Studio M2 already includes native Windows FFmpeg/FFprobe frame extraction, SRT/VTT import, and Gemini multimodal analysis without extra external CLI installs. |
| **REA Video** (`JuneYaooo/rea-video` / `reavideo.ai`) | https://github.com/JuneYaooo/rea-video | CLI Tool + Agent Skill for shot-by-shot reverse engineering (`VIDEO.md`) | **Apache License 2.0** (Copyright © 2026 JuneYaooo) | Supports Antigravity natively via `npx skills add JuneYaooo/rea-video -g -a antigravity -y` (requires Python 3.10+ & FFmpeg) | **Specification Adapted + Optional External Skill**: Adopted the structured `VIDEO.md` shot-by-shot breakdown schema natively inside M2 Video Reference Lab (`GET/POST /references/{id}/video-md`), while keeping the external skill optional. |
| **Shot Director** (`AustinZ21/cinematic-skills`) | https://github.com/AustinZ21/cinematic-skills | Agent Skills (`shot-director`, `still-to-film`) | **MIT License** | Agent skill folder (`~/.agents/skills`), markdown-based workflows | **Adapted to Storyboard Studio**: Adapted shot language, camera angle/movement choreography, and depth parallax controls directly into Storyboard Studio (`scenes.shot_plan_json`) and Three.js `CameraRig`. |
| **Anthropic Skills (`webapp-testing`)** (`anthropics/skills`) | https://github.com/anthropics/skills | Official Agent Skills Collection (`webapp-testing` Playwright toolkit) | **Apache License 2.0** for `webapp-testing` & technical example skills (note: some document skills use separate source-available terms) | Optional local Playwright testing utility | **Not a Runtime Dependency**: Kept strictly optional; AI Content Studio uses its own `pytest` + PowerShell + Remotion verification suite. |

## 2. Core Production Runtime Dependencies Added in M10 Filmmaking Upgrade

| Package | Version | License | Purpose |
|---|---|---|---|
| `three` | `0.172.0` | MIT | WebGL 3D scene graph, painted geometry, cameras, lighting, fog |
| `@types/three` | `0.172.0` | MIT | TypeScript definitions matching `three@0.172.0` |
| `@react-three/fiber` | `8.17.10` | MIT | Declarative React 18 renderer for Three.js (pinned to v8 for React 18 compatibility) |
| `@remotion/three` | `4.0.551` | Remotion License (Free for individuals & small teams ≤ 3 people; company license required for larger orgs — see https://remotion.dev/license) | Frame-accurate `ThreeCanvas` integration with Remotion timeline |
| `remotion` / `@remotion/*` | `4.0.551` | Remotion License (see above) | Programmatic video composition, preview player, headless MP4 renderer |
| `librosa` | `1.0.1` | ISC | 100% local Python audio DSP (RMS waveform, onset, beat, BPM, segmentation) |
| `FFmpeg` / `FFprobe` | `9.1` | LGPL / GPL (external CLI binary, invoked as subprocess) | Local media probing, audio mixing/ducking, subtitle burn-in, frame extraction |
| `@fontsource/be-vietnam-pro` & `@fontsource/source-code-pro` | `5.1.1` | SIL OFL 1.1 | Offline Vietnamese-complete typography for Remotion & captions |

## 3. Attribution Notices

- Portions of the 2D-in-3D animated short production methodology and Style Blueprint workflow are inspired by `mromidev/claude-animated-shorts` (MIT), `CloudAI-X/threejs-skills` (MIT), `AustinZ21/cinematic-skills` (MIT), and the open `VIDEO.md` shot-breakdown format from `JuneYaooo/rea-video` (Apache-2.0).
- All source code in AI Content Studio's Three.js + Remotion engine is freshly authored in TypeScript/Python to integrate cleanly with AI Content Studio's database schema, Obsidian Suite UI, and Windows Intel UHD 730 hardware profile.
