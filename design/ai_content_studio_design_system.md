---
name: "AI Content Studio — Obsidian Suite"
description: "Dark cinematic design system for a professional AI filmmaking and knowledge video production studio."
---

## Overview

Obsidian Suite is built for independent AI filmmakers, technical educators, and visual storytellers working in long creative sessions. Inspired by color-grading suites and non-linear video editors, it pairs a deep graphite canvas with disciplined hairline borders, crisp geometric-grotesque typography, and restrained violet and cyan accents that highlight active pipelines without visual noise.

## Colors

The palette anchors on deep graphite neutrals (`#101216` to `#232A34`) to keep video thumbnails, storyboards, and rendered frames as the primary focal point. Violet (`#8B7CFF`) marks primary creative actions and AI film workflows; cyan (`#55B8C8`) marks knowledge-video workflows and secondary telemetry; emerald (`#47C992`) signals completed renders and healthy quotas.

- **Background & Surfaces:** Step outward from `#101216` (canvas) to `#15191F` (sidebar), `#1B2028` (panels and cards), and `#232A34` (elevated controls and hover states).
- **Borders:** Subtle `#303846` 1px outlines separate structural panes and cards without heavy drop shadows.
- **Accents & Status:** Violet `#8B7CFF`, cyan `#55B8C8`, and emerald `#47C992` are reserved for interactive focus, workflow identity, and live job status—never decorative gradients.

```yaml
colors:
  background: "#101216"
  on-background: "#F3F5F8"
  sidebar: "#15191F"
  on-sidebar: "#F3F5F8"
  panel: "#1B2028"
  on-panel: "#F3F5F8"
  elevated: "#232A34"
  on-elevated: "#F3F5F8"
  border: "#303846"
  on-surface: "#F3F5F8"
  on-surface-muted: "#9AA4B2"
  primary: "#8B7CFF"
  on-primary: "#101216"
  primary-container: "#2A039D"
  on-primary-container: "#E4DFFF"
  secondary: "#55B8C8"
  on-secondary: "#101216"
  secondary-container: "#00363D"
  on-secondary-container: "#9AF0FF"
  success: "#47C992"
  on-success: "#101216"
  success-container: "#133326"
  on-success-container: "#A7F3D0"
  warning: "#E19E29"
  on-warning: "#101216"
  error: "#FF5449"
  on-error: "#101216"
```

## Typography

**Mulish** provides crisp geometric authority for workspace headings and card titles, **Instrument Sans** delivers high-legibility UI labels and body copy across dense production controls, and **Source Code Pro** formats timecodes, token counts, model identifiers, and render metrics with tabular precision.

```yaml
typography:
  display-lg:
    fontFamily: "Mulish"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Mulish"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Mulish"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 32px
    letterSpacing: -0.3px
  headline-md:
    fontFamily: "Mulish"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.2px
  title-lg:
    fontFamily: "Mulish"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.6px
  mono-sm:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
  mono-xs:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0px
```

## Layout & Spacing

The desktop shell uses a fixed 240px left sidebar (`#15191F`), a 56px top utility bar, and a fluid 12-column workspace grid on a strict 4px/8px rhythm. Cards and panels use 16px–24px internal padding and 16px–24px grid gaps so media previews breathe without feeling sparse.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 28px
```

## Elevation & Depth

Depth is communicated strictly through tonal stepping (`#101216` -> `#15191F` -> `#1B2028` -> `#232A34`) paired with 1px `#303846` structural borders. Drop shadows are omitted on resting surfaces to preserve the flat, calibrated NLE aesthetic.

## Shapes

Controlled, technical radii keep frames crisp: 6px for compact badges and inputs, 8px for buttons and sidebar items, 12px for project cards and panels, and 16px for hero creation cards.

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are immediate and mechanical. Hover states and border highlights resolve in 120ms with no bounce or decorative looping animations.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

Copy is concise, production-oriented, and free of marketing hype. Use sentence case for UI headings and labels, title case for navigation groups in uppercase micro-labels (`WORKSPACE`, `PRODUCTION`, `SYSTEM`), and `tabular-nums` monospace for durations (`04:18`), resolutions (`4K · 24fps`), and credit/cost figures.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
