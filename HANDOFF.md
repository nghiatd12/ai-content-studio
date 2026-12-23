# AI Content Studio — Technical Handoff Document

> **Cập nhật lần cuối:** 2026-12-23  
> **Phiên bản:** `0.2.0` (Hoàn thiện **M0–M9** + **Google Flow Bridge** cho gói Google AI Pro)  
> **Môi trường mục tiêu:** Windows 10/11 (64-bit), chạy cục bộ 1 người dùng (Local-first), gọi AI APIs qua Internet.  
> **Ngôn ngữ giao diện:** 100% tiếng Việt theo hệ thống thiết kế **Obsidian Suite**.

---

## 1. Tóm tắt kiến trúc & Mục tiêu sản phẩm

**AI Content Studio** là ứng dụng sáng tạo nội dung và sản xuất video cá nhân chạy local trên Windows:
- **Backend:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, SQLite (WAL mode + Foreign Keys + FTS5), worker hàng đợi tác vụ bền vững trong SQLite, tích hợp FFmpeg/FFprobe cục bộ.
- **Frontend:** React 18, TypeScript, Vite 6, Tailwind CSS theo **Obsidian Suite** (`#101216` background, `#15191F` sidebar, `#1B2028` panel, `#232A34` elevated, `#303846` border, `#F3F5F8` text, `#9AA4B2` muted, `#8B7CFF` violet, `#55B8C8` cyan, `#47C992` success; fonts `Mulish`, `Instrument Sans`, `Source Code Pro`).
- **Quy tắc an toàn & trung thực cốt lõi:**
  - Không bao giờ đưa API key xuống frontend, không ghi secret vào log (`redact_secrets`), không commit `.env`, `data/`, `storage/`.
  - Không giả lập kết quả AI ở production; dữ liệu hiển thị lấy từ SQLite thật.
  - "AI học từ video tham khảo" được triển khai bằng **lưu trữ tri thức có cấu trúc + truy xuất RAG / SQLite FTS5** kèm minh chứng timestamp/keyframe (không fine-tune model).
  - **Google Flow Bridge** hoạt động hoàn toàn theo cơ chế **Human-in-the-loop** (không browser automation, không cookie/session injection, không undocumented APIs).

---

## 2. Trạng thái triển khai chi tiết

| Module / Milestone | Trạng thái | Chi tiết đã kiểm chứng |
|---|---|---|
| **M0 — Foundation & 16 Stitch Screens** | `Implemented` | FastAPI, SQLite WAL, Alembic, persistent worker, local storage, React/Vite/Tailwind App Shell (sidebar 240px, topbar 56px), đủ 16/16 routes thật. |
| **M1 — Studio kiến thức (Knowledge Studio)** | `Implemented` | Tạo/sửa/xóa dự án, tài liệu nguồn, gọi Gemini Text thật (`google-genai`), Brief/Outline/Script có cấu trúc, sửa từng phân đoạn, AI viết lại/đổi Hook/Kết/rút gọn/mở rộng, lưu & so sánh nhiều phiên bản, phê duyệt. |
| **M2 — Phòng lab phân tích video tham khảo** | `Implemented` | Upload-first (MP4/MOV/WebM/MKV), FFprobe validation, thumbnail, tách audio, FFmpeg scene-detection keyframes, YouTube/TikTok oEmbed metadata chính thức (zero scraping), fallback transcript/SRT, phân tích đa phương thức qua Gemini Files API, báo cáo 7 tab + Timeline tua cảnh + duyệt bài học (`CreativeInsight`). |
| **M3 — Kho kiến thức sáng tạo (Creative KB)** | `Implemented` | Lưu bài học đã duyệt thành `CreativeTechnique` có nguồn minh chứng, `StyleCollection` đa kỹ thuật/đa video, sửa/gộp/tách/lưu trữ, tìm kiếm toàn văn **SQLite FTS5** hỗ trợ tiếng Việt có dấu & không dấu (gồm `đ/Đ`), 11 danh mục và trang Chi tiết kiến thức (6 thẻ DNA). |
| **M4 — Tạo nội dung từ kiến thức đã học** | `Implemented` | Chọn nhiều Style/Technique + 6 chế độ áp dụng (`CAMERA`, `EDITING`, `VISUAL`, `STORYTELLING`, `AUDIO`, `COMBINED`), xem trước ngữ cảnh RAG/FTS5, Gemini sinh kịch bản nguyên bản kèm giải thích áp dụng từng đoạn, **Originality Guard** kiểm tra trùng 6-gram với transcript nguồn. |
| **M5 — Studio phân cảnh & Studio hình ảnh** | `Implemented` | Chuyển kịch bản thành `Scene` + `StoryboardVersion`, thêm/sửa/xóa/sắp xếp/tách/gộp cảnh, khóa bảo vệ cảnh đã duyệt, Character/Location/Visual Bible kèm ảnh tham chiếu; `GeminiImageProvider` tạo 1–4 ứng viên ảnh, so sánh 2 ảnh, gắn vào cảnh. |
| **M6 — Video Generation & Google Flow Bridge** | `Implemented` | **Google Flow Bridge** là luồng tạo video chính cho gói Google AI Pro (`GoogleFlowManualProvider`, `https://labs.google/fx/tools/flow`, `0 USD phí API`): xuất Flow Package ZIP từng cảnh & toàn dự án, sao chép prompt 1 chạm, nhập nhiều MP4 cùng lúc có tự khớp cảnh (`SC-01`...) + FFprobe metadata, khóa bảo vệ take đã duyệt (`approval_locked`), trình phân tích **Google Takeout / Flow ZIP Archive** tự thích nghi có báo cáo tệp không nhận diện được. `GeminiVideoApiProvider` (Veo) & `KlingVideoApiProvider` tắt mặc định trong Cài đặt (`enable_paid_video_api=False`), tuyệt đối không tự fallback sang API trả phí. |
| **M7 — Giọng đọc AI (TTS), Phụ đề & Render FFmpeg** | `Implemented` | `GeminiTTSProvider` (`gemini-3.8-flash-tts`, `v1beta`, tự bọc header RIFF WAV, hỗ trợ tiếng Việt giọng `Kore`...), tải nhạc nền/SFX kèm ghi chú bản quyền, tự sinh phụ đề `.SRT`, FFmpeg render MP4 (720p/1080p/4K có nhãn Upscale trung thực, audio ducking, fade, `apad` A/V sync, burn-in subtitles) & trang **Thư viện video**. |
| **M8 — Studio phim AI (AI Film Studio)** | `Implemented` | Dự án Phim AI (`/ai-film-studio`), Story Bible (Logline, Premise, Theme, World, 3 Hồi, Ending), khóa nhân vật/bối cảnh, biên kịch đa cảnh Gemini & **Continuity Checker**. |
| **M9 — Sao lưu, Chẩn đoán & Đóng gói Windows** | `Implemented` | Backup trực tuyến SQLite + media thành ZIP kèm SHA-256 `manifest.json`, kiểm tra toàn vẹn (`/verify`), khôi phục có xác nhận (`/restore`), dọn tệp tạm, chẩn đoán ẩn bí mật, script PowerShell tự xử lý xung đột cổng (`start-local.ps1`, `stop-local.ps1`). |
| **Quản lý chi phí 3 nguồn độc lập** | `Implemented` | Tách biệt rõ `SUBSCRIPTION_CREDITS` (Google AI Pro Flow = `$0.00` phí API), `API_BILLING` (Pay-as-you-go), và `EXTERNAL_PAID_CREDITS` (Kling/bên thứ ba) trong DB, API và trang `/usage-costs`. |

### Trạng thái thực tế các AI Provider & Model (đã xác minh live)
- **`gemini_text` (`gemini-3.1-flash-lite`)**: `Implemented & Verified Live` — hoạt động ổn định trên Free Tier Gemini API cho viết kịch bản, phân tích video và tạo storyboard. *(Lưu ý: `gemini-2.5-flash` cũ đã bị Google ngừng cấp cho tài khoản mới nên đã nâng cấp mặc định lên `gemini-3.1-flash-lite`.)*
- **`gemini_tts` (`gemini-3.8-flash-tts`, `api_version="v1beta"`)**: `Implemented & Verified Live` — tạo giọng đọc tiếng Việt WAV chất lượng tốt trên Free Tier.
- **`gemini_image` (`gemini-3.1-flash-lite-image`, `api_version="v1beta"`)**: `Implemented (Quota-dependent)` — SDK/endpoint đã xác minh, tài khoản Free Tier hiện có `limit: 0` (`429 RESOURCE_EXHAUSTED`) nếu chưa bật API Billing.
- **`google_flow_manual` (Google Flow Bridge)**: `Implemented & Verified Live E2E` — luồng chính dùng credit gói **Google AI Pro** trên `https://labs.google/fx/tools/flow` (`$0.00` phí API). Đã chạy thực tế E2E tạo 4 clip 720p từ Google Flow + nhập batch + ghép TTS tiếng Việt + phụ đề + render MP4 1080p hoàn chỉnh.
- **`google_veo` (`GeminiVideoApiProvider`, `veo-3.1-fast-generate-preview`)**: `Implemented (Opt-in Paid API)` — mặc định tắt trong Cài đặt; yêu cầu bật `enable_paid_video_api` và tài khoản/key có quyền Veo API.
- **`kling_video` (`KlingVideoApiProvider`)**: `Pending credentials` — chỉ kích hoạt khi cấu hình `KLING_ACCESS_KEY` / `KLING_SECRET_KEY` và bật `enable_paid_video_api`.

---

## 3. Cấu trúc thư mục chính

```text
ai-content-studio/
├── backend/
│   ├── alembic/versions/          # 7 migrations: 0001_initial_m0_m1 -> 0007_google_flow_bridge
│   ├── app/
│   │   ├── api/v1/                # REST endpoints (projects, references, knowledge, storyboard, production, film, system)
│   │   ├── core/                  # config.py, database.py, storage.py, logging_utils.py (redact_secrets)
│   │   ├── models/                # SQLAlchemy 2.x ORM models (entities, reference_lab, knowledge_base, storyboard, production)
│   │   ├── providers/             # Provider adapters (gemini, gemini_video, gemini_image, gemini_tts, google_veo, google_flow_manual, registry)
│   │   ├── schemas/               # Pydantic v2 request/response schemas (gồm flow_bridge.py)
│   │   ├── services/              # Business logic (knowledge, media, reference_lab, kb, knowledge_apply, storyboard, video_take, google_flow_bridge, render, film, backup, system)
│   │   └── worker/                # Persistent SQLite job queue runner
│   ├── tests/                     # 30 pytest tests (29 passed, 1 opt-in live Gemini smoke)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts          # Typed REST API client
│   │   ├── components/            # AppShell, Primitives, flow/GoogleFlowBridgePanel.tsx
│   │   ├── pages/                 # Đủ 16 màn hình Obsidian Suite
│   │   └── types/api.ts           # Full TypeScript contracts
│   └── package.json
├── scripts/
│   ├── setup-local.ps1            # Tạo .env, .venv, cài pip/npm, migrate DB
│   ├── start-local.ps1            # Khởi động Backend + Worker + Frontend (tự tránh xung đột cổng, không cần admin)
│   ├── stop-local.ps1             # Dừng sạch toàn bộ tiến trình local theo PID
│   └── run-tests.ps1              # Chạy Alembic + pytest + tsc + vite build
├── .kiro/                         # Steering & Specs (đồng bộ với docs/)
├── docs/                          # Implementation Plan, Specs mirror, WINDOWS_PACKAGING_EVALUATION.md
├── design/                        # Design System Obsidian Suite, Stitch PNG references & prototypes
├── .env.example                   # Mẫu biến môi trường (KHÔNG chứa key thật)
├── .gitignore                     # Chặn tuyệt đối .env, data/, storage/, .venv/, node_modules/, dist/
├── README.md
└── HANDOFF.md                     # Tài liệu bàn giao này
```

---

## 4. Hướng dẫn cài đặt & chạy trên máy Windows mới

### Yêu cầu
- Windows 10/11 (64-bit)
- Python 3.12+
- Node.js 20+ / 22 LTS
- FFmpeg & FFprobe (đặt trong `PATH` hoặc `%LOCALAPPDATA%\Programs\ffmpeg\bin`)

### Cài đặt (PowerShell tại thư mục gốc repo)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-local.ps1
```

Mở file `.env` mới tạo và điền khóa API cá nhân (từ [Google AI Studio](https://aistudio.google.com/apikey)):
```env
GEMINI_API_KEY=your_real_gemini_api_key_here
GEMINI_TEXT_MODEL=gemini-3.1-flash-lite
GEMINI_VIDEO_MODEL=gemini-3.1-flash-lite
GEMINI_IMAGE_MODEL=gemini-3.1-flash-lite-image
GEMINI_TTS_MODEL=gemini-3.8-flash-tts
```

### Khởi động & Dừng ứng dụng
```powershell
# Khởi động (tự migrate DB, bật Backend :8000, Worker nền, Frontend :5173 hoặc cổng trống kế tiếp)
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1

# Dừng toàn bộ tiến trình local
powershell -ExecutionPolicy Bypass -File .\scripts\stop-local.ps1
```

### Chạy kiểm thử đầy đủ
```powershell
# Kiểm thử tự động (Alembic + 29 pytest + tsc --noEmit + vite build)
powershell -ExecutionPolicy Bypass -File .\scripts\run-tests.ps1

# Smoke test gọi Gemini API thật (chỉ chạy khi bật chủ động)
cd backend
$env:RUN_LIVE_GEMINI_SMOKE="1"
.\.venv\Scripts\pytest.exe -m live_gemini -v
```

---

## 5. Lịch sử Database Migrations (Alembic)

1. `0001_initial_m0_m1` — Projects, Briefs, Research Sources, Scripts/Versions, Approvals, Jobs/Events, Provider Configs, Usage Ledger, App Settings.
2. `0002_m2_reference_lab` — Assets, Reference Videos, Transcripts/Segments, Keyframes, Video Analyses/Segments, Creative Insights.
3. `0003_m3_creative_knowledge_base` — Creative Techniques, Style Collections, M:N mappings, Style Sources, SQLite FTS5 virtual tables.
4. `0004_m4_style_applications` — `content_style_applications` (RAG attribution & originality guard records).
5. `0005_m5_storyboard_visual` — Storyboards, Storyboard Versions, Scenes, Project Bibles, Visual Candidates.
6. `0006_m6_m7_m8_m9_production_suite` — Video Takes, Audio Tracks, Subtitle Tracks, Render Outputs, Film Story Bibles, Continuity Issues.
7. `0007_google_flow_bridge` — `video_takes.billing_source`, `video_takes.approval_locked`, `video_takes.reference_asset_ids_json`, `usage_ledger.billing_source`.

---

## 6. Lưu ý kỹ thuật quan trọng cho người phát triển tiếp

1. **Windows PowerShell 5.1 & NTFS:**
   - Luôn dùng `npm.cmd` (không gọi `npm.ps1` dễ bị chặn ExecutionPolicy).
   - Tuyệt đối không đưa dấu `:` vào tên file xuất trên Windows (tránh lỗi NTFS Alternate Data Stream — đã xử lý trong `render_service.py`: `preset_key.lower().replace(":", "x")`).
2. **Google GenAI SDK (`google-genai`):**
   - `gemini-3.8-flash-tts`, `gemini-3.1-flash-lite-image` và `veo-*` yêu cầu truyền `http_options={"api_version": "v1beta"}` (mặc định SDK dùng `v1` sẽ trả `404`).
   - `SessionLocal` dùng `expire_on_commit=False`; sau khi commit cần gọi `db.expire_all()` nếu reload relationship trong cùng phiên.
3. **FFmpeg A/V Sync:**
   - Khi trộn audio trong `render_service.py`, luôn giữ filter `apad` + `-t {total_video_sec}` để tránh `-shortest` cắt cụt video khi audio ngắn hơn.
4. **An toàn chi phí & bảo mật:**
   - Giữ `prefer_google_flow_subscription=True` và `enable_paid_video_api=False` mặc định.
   - Kiểm tra bundle frontend sau khi build bảo đảm không chứa chuỗi `AIza` hay bí mật nào.

---

## 7. Đề xuất phát triển tiếp theo (Backlog)

1. **Tự động khớp thời lượng giọng đọc (TTS) với tổng thời lượng clip video trong FFmpeg Render:**
   - Hiện nếu file giọng đọc dài hơn tổng video (ví dụ TTS 38.8s vs 4 clip Flow 32s), phần cuối âm thanh sẽ bị cắt tại mốc 32s. Nên bổ sung tùy chọn tự khớp trong tab M7: tự điều chỉnh tốc độ giọng đọc nhẹ (`atempo` trong biên 1.0–1.25×) hoặc kéo nhẹ khung hình cuối/phát TTS theo từng phân cảnh (`scene_id`) để khớp khít 100% lời thoại & phụ đề.
2. **Dịch chuẩn hóa 100% tiếng Anh cho trường `Camera / Lighting / Mood` trong `_compose_flow_prompt`:**
   - Hiện dòng đầu của `video_prompt` là tiếng Anh nhưng metadata `Camera/Lighting/Mood` lấy từ Storyboard tiếng Việt. Chuyển hẳn phần nối thêm trong `prepared_prompt` sang tiếng Anh chuẩn điện ảnh + thêm tùy chọn `No spoken dialogue` giúp Veo trên Google Flow bám sát góc máy hơn nữa.
3. **Code-splitting frontend Vite:**
   - Tách chunk theo route (`React.lazy`) để giảm kích thước bundle JS chính (`~580 kB` hiện tại xuống dưới `500 kB`).
4. **Bổ sung Transcription cục bộ (tuỳ chọn Whisper local):**
   - Cho phép tách phụ đề tự động offline từ video tham khảo M2 khi không muốn gửi media lên API.
5. **Kiểm thử live `KlingVideoApiProvider`:**
   - Xác minh thực tế endpoint & phản hồi khi người dùng cung cấp `KLING_ACCESS_KEY` / `KLING_SECRET_KEY`.
