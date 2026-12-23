# AI Content Studio — Design System Steering (Obsidian Suite)

Authoritative source: `design/ai_content_studio_design_system.md` and `design/references/screens/*.png`.

## Color Palette (Obsidian Suite)
| Token | Hex | Usage |
|---|---|---|
| `background` | `#101216` | Main canvas |
| `sidebar` | `#15191F` | Left sidebar & top bar |
| `panel` | `#1B2028` | Cards, panels, inputs |
| `elevated` | `#232A34` | Active nav items, elevated controls, hover states |
| `border` | `#303846` | 1px structural borders (no heavy drop shadows) |
| `on-surface` | `#F3F5F8` | Primary text |
| `on-surface-muted` | `#9AA4B2` | Secondary / helper text |
| `primary` | `#8B7CFF` | Primary creative actions & AI Film accents |
| `primary-container` | `#2A039D` | Primary badge/icon container (`on`: `#E4DFFF`) |
| `secondary` | `#55B8C8` | Knowledge Studio & telemetry accents |
| `secondary-container` | `#00363D` | Secondary badge/icon container (`on`: `#9AF0FF`) |
| `success` | `#47C992` | Approved / completed / healthy status |
| `success-container` | `#133326` | Success badge surface (`on`: `#A7F3D0`) |
| `warning` | `#E19E29` | Fact-check warnings / pending / caution |
| `error` | `#FF5449` | Errors / failures / destructive states |

## Typography
- **Headings / Display**: `Mulish` (600, 700)
- **Body / Labels / Controls**: `Instrument Sans` (400, 500, 600)
- **Timecode / Metrics / Model IDs**: `Source Code Pro` (500) with `tabular-nums`
- **Icons**: Material Symbols Outlined (consistent 16px–20px stroke styling)

## Layout & Spacing
- Fixed left sidebar: `240px` (`w-60`), collapsible/scrollable on smaller screens, grouped into 4 sections:
  1. `KHÔNG GIAN LÀM VIỆC` (Tổng quan, Studio kiến thức, Studio phim AI, Dự án)
  2. `SẢN XUẤT` (Studio phân cảnh, Studio hình ảnh, Trung tâm tạo nội dung, Thư viện video)
  3. `THƯ VIỆN SÁNG TẠO` (Phân tích video, Thư viện tham khảo, Kho kiến thức sáng tạo, Tạo từ kiến thức / Bộ sưu tập phong cách)
  4. `HỆ THỐNG` (Nhà cung cấp AI, Mức sử dụng & chi phí, Cài đặt)
- Top utility bar: `56px` (`h-14`), breadcrumb on left, search + real system/backend health pill + notifications button on right.
- Main grid: 12-column fluid grid (`8 + 4` split on studio/dashboard pages), `28px` page margin, `24px` major gaps, `4px/8px` spacing rhythm.
- Radii: `6px` badges/inputs, `8px` buttons/nav items, `12px` panels/cards, `16px` hero creation cards.
- Motion: `120ms ease-out` state changes; no decorative looping animations.

## Mockup Adjustments (Mandatory)
- Replace hardcoded Stitch profile ("Gói Pro", SaaS login) with local studio profile ("Hồ sơ cục bộ · Windows Local").
- Replace fake credits/invoices/payment cards in `Usage & Costs` with real token usage, estimated costs (or `Chưa xác định`), and user-set local budget.
- Replace fake connected providers & latencies in `AI Providers` with real backend configuration status (`Đã cấu hình` / `Chưa cấu hình`) and real connection test results.
- Localize English category pills from Stitch (`Cinematic Daily Vlog` -> `Vlog điện ảnh đời thường`, `Documentary` -> `Phim tài liệu`, `Educational Videos` -> `Video giáo dục`, etc.).
