# AI Content Studio (Windows Local)

Ứng dụng sáng tạo nội dung và sản xuất video cá nhân chạy cục bộ trên Windows, giao diện 100% tiếng Việt theo hệ thống thiết kế **Obsidian Suite**.

## Trạng thái triển khai hiện tại

| Thành phần / Milestone | Trạng thái | Ghi chú |
|---|---|---|
| **M0 — Nền tảng & 16 màn hình Stitch** | **Implemented** | FastAPI, SQLite WAL + Alembic, Worker nền, Local Storage, React + TypeScript + Vite + Tailwind (Obsidian Suite), đủ 16 routes. |
| **M1 — Studio kiến thức (Knowledge Studio)** | **Implemented** | Tạo/sửa/xóa dự án, thêm tài liệu nguồn, gọi Google Gemini thật qua SDK `google-genai`, structured output (brief, dàn ý, kịch bản, cảnh báo kiểm chứng), sửa từng phân đoạn, AI viết lại/đổi Hook/Kết/rút gọn/mở rộng, lưu nhiều phiên bản, so sánh phiên bản, phê duyệt và lưu bền vững SQLite. |
| **Google Gemini (`gemini_text`)** | **Implemented (Pending credentials nếu chưa điền `.env`)** | Sử dụng SDK chính thức `google-genai` và `GEMINI_API_KEY` ở backend. |
| **FFmpeg Local (`ffmpeg_local`)** | **Implemented & Configured** | Đã cài `FFmpeg 9.1` & `FFprobe 9.1` tại `%LOCALAPPDATA%\Programs\ffmpeg\bin`, phục vụ kiểm tra media, thumbnail, trích xuất âm thanh và phát hiện chuyển cảnh/keyframe cho M2 (và render M7). |
| **M2 — Phòng lab phân tích video tham khảo** | **Implemented** | Upload-first (MP4/MOV/WebM/MKV), FFprobe validation, tạo thumbnail, tách audio, FFmpeg scene-detection keyframes, official YouTube/TikTok oEmbed metadata (không scraping), fallback transcript/SRT, phân tích đa phương thức thật qua Gemini `google-genai` Files API, báo cáo 7 tab + Timeline có nút tua cảnh + chọn duyệt bài học sáng tạo (`CreativeInsight`). |
| **M3 — Kho kiến thức sáng tạo (Creative Knowledge Base)** | **Implemented** | Lưu bài học đã duyệt thành `CreativeTechnique` có nguồn minh chứng (video gốc, timestamp, keyframe, mã phân tích), tạo/quản lý `StyleCollection` nhiều kỹ thuật & nhiều video, sửa/gộp/tách/lưu trữ, tìm kiếm toàn văn **SQLite FTS5** hỗ trợ tiếng Việt có dấu/không dấu, 11 danh mục Việt hóa và màn hình **Chi tiết kiến thức** (6 thẻ DNA, ví dụ cảnh quay, mẫu prompt sao chép nhanh). |
| **M4 — Tạo nội dung từ kiến thức đã học** | **Implemented** | Chọn nhiều `StyleCollection` / `CreativeTechnique`, chọn 6 chế độ áp dụng (`CAMERA`, `EDITING`, `VISUAL`, `STORYTELLING`, `AUDIO`, `COMBINED`), xem trước ngữ cảnh truy xuất RAG/FTS5, gọi Gemini tạo Content Brief + Kịch bản + Đề xuất Storyboard nguyên bản kèm giải thích áp dụng từng phân đoạn, kiểm tra chống trùng n-gram với transcript nguồn (Originality Guard) và lưu thành Project Kiến thức chuẩn (bảng `content_style_applications`). |
| **M5 — Studio phân cảnh & Studio hình ảnh** | **Implemented** | Chuyển kịch bản thành danh sách phân cảnh (`Scene`) có cấu trúc kèm lịch sử phiên bản (`StoryboardVersion`), thêm/sửa/xóa/sắp xếp/tách/gộp cảnh, bảo vệ khóa cảnh đã duyệt chống ghi đè, quản lý Character/Location/Visual Bible kèm tải ảnh tham chiếu; tạo nhiều ứng viên hình ảnh (mặc định 2, tối đa 4) qua `GeminiImageProvider` (`google-genai` `response_modalities=["IMAGE"]`), xác nhận chi phí rõ ràng, so sánh 2 ảnh, chọn/yêu thích/loại bỏ, gắn ảnh chủ đạo vào cảnh và ghi nhận `UsageLedger`. |
| **Google Gemini Image (`gemini_image`)** | **Implemented (Pending credentials nếu chưa điền `.env`)** | Sử dụng SDK chính thức `google-genai` (`generate_content` + `ImageConfig`), cấu hình Model ID qua `GEMINI_IMAGE_MODEL` hoặc trang Nhà cung cấp AI. |
| **M6 — Video Generation & Google Flow Bridge** | **Implemented** | **Google Flow Bridge** (quy trình video chính cho gói Google AI Pro — 0 USD phí API, human-in-the-loop tại `https://labs.google/fx/tools/flow`): xuất Flow Generation Package theo từng cảnh hoặc cả dự án (ZIP gồm prompt, metadata, ảnh tham chiếu, Character Bible), sao chép prompt 1 chạm, nhập nhiều clip MP4 cùng lúc có tự ghép theo cảnh, khóa bảo vệ take đã duyệt, trình phân tích **Google Takeout / Flow ZIP Archive** tự thích nghi, tách bạch 3 nguồn chi phí (`Subscription Credits` / `API Billing` / `External Paid Credits`). `GeminiVideoApiProvider` (Veo) và `KlingVideoApiProvider` tắt mặc định, chỉ chạy khi bật chủ động + có credentials hợp lệ. |
| **M7 — Giọng đọc AI (TTS), Phụ đề & Render FFmpeg** | **Implemented** | Adapter chính thức `GeminiTTSProvider` (`response_modalities=["AUDIO"]` + WAV chuẩn), hỗ trợ giọng tiếng Việt, tải nhạc nền/SFX kèm ghi chú bản quyền, phụ đề SRT tự sinh theo cảnh, FFmpeg render MP4 (9:16, 16:9, 720p/1080p/4K gắn nhãn Upscale trung thực, audio ducking, fade, phụ đề mềm/burn-in) và màn hình **Thư viện video** (`/video-library`). |
| **M8 — Studio phim AI (AI Film Studio)** | **Implemented** | Dự án Phim AI (`/ai-film-studio`), Story Bible (Logline, Premise, Theme, World, 3 Hồi, Ending), Nhân vật & Bối cảnh khóa nhất quán, biên kịch đa phân cảnh Gemini và trình quét **Tính nhất quán (Continuity Checker)**. |
| **M9 — Sao lưu, Chẩn đoán & Đóng gói Windows** | **Implemented** | Sao lưu trực tuyến SQLite + media thành gói ZIP kèm kiểm tra SHA-256 (`POST /system/backups`, `/verify`, `/restore`), dọn tệp tạm, trang Chẩn đoán ẩn bí mật (`redact_secrets`), nâng cấp `scripts/start-local.ps1` (tự xử lý xung đột cổng, không cần admin) & `scripts/stop-local.ps1`, kèm đánh giá đóng gói [WINDOWS_PACKAGING_EVALUATION.md](docs/WINDOWS_PACKAGING_EVALUATION.md). |
| **M10 — Remotion Video Production Engine** | **Implemented** | Tích hợp gói `remotion/` (Remotion `4.0.551`) cùng `@remotion/player` xem trước trực tiếp trong **Trung tâm tạo nội dung → tab Remotion Studio (M10)**: hỗ trợ 3 chế độ sản xuất (`MOTION_GRAPHICS`, `CINEMATIC_AI`, `REAL_FOOTAGE`), thư viện component hoạt hình vector 2D tái sử dụng (thành phố công nghệ parallax, đoàn tàu chuyển động, bàn làm việc & nhân vật lập trình viên SVG, terminal code, kinetic typography tiếng Việt chuẩn dấu offline với `Be Vietnam Pro`, phụ đề động, trộn giọng đọc + nhạc nền auto-ducking), AI thiết kế JSON Motion Config từ Storyboard và render MP4 thực tế `1080×1920` / `1920×1080` (`30/60 FPS`) bằng Headless Chromium. |
| **Audio System Update — Singing, Narration & Strict Free-Only Architecture** | **Implemented** | Hỗ trợ 3 chế độ âm thanh (`MUSIC_VIDEO`, `NARRATION`, `HYBRID`) với chính sách mặc định **`AUDIO_MODE=FREE_ONLY`** (`ALLOW_PAID_PROVIDERS=false`, `ALLOW_PAID_API_CALLS=false`, `ENABLE_AUTO_BILLING=false` — khóa cứng HTTP 403 mọi Music API trả phí `Google Lyria` / `ElevenLabs` / `Mureka`). Kích hoạt `ManualMusicProvider` (`FREE_WEB_MANUAL`), `LocalAudioProvider` (`FREE_LOCAL`), `ManualVoiceRecordingProvider` (ghi âm mic ngay trên trình duyệt), `ExternalTTSManualImportProvider`, `LocalTTSProvider` (tự kiểm tra voice `vi-VN` cục bộ trung thực), bộ phân tích **FFprobe + FFmpeg + Python + Librosa** cục bộ (RMS waveform, onset, beat, BPM, phân đoạn), trình chỉnh **Music Timeline kéo-thả mốc từng câu hát**, và 8 component Remotion (`LyricsAnimation`, `WordHighlight`, `KaraokeText`, `BeatSyncAnimation`, `MusicVisualizer`, `AnimatedBackground`, `SceneTransition`, `VoiceoverSubtitle`). |
| **M10 Extension — Antigravity AI Filmmaking Pipeline (Three.js + Remotion)** | **Implemented** | Mở rộng hệ thống với `three@0.172.0` + `@react-three/fiber@8.17.10` + `@remotion/three@4.0.551` (12 component 2D-trong-3D tái sử dụng: `AnimatedCharacter`, `CharacterController`, `ThreeDEnvironment`, `AnimatedCamera`, `CameraRig`, `ParallaxLayer`, `AnimatedBackground`, `AnimatedProps`, `LightingController`, `PostProcessing`, `SceneTransition`, `AnimatedTypography`), xuất **VIDEO.md** shot-by-shot ở M2, trình biên tập **Style Blueprint (`STYLE_BLUEPRINT.md`)** có phiên bản & RAG retrieval, Shot Director + Thư viện Nhân vật/Bối cảnh tái sử dụng, **Caption Engine** (`words.json` + `captions.ass` tiếng Việt 1–3 từ/nhóm + soát lỗi), xuất tuần tự **Clean Master + Captioned Final** kèm báo cáo QA 8 hạng mục tối ưu cho **Intel UHD Graphics 730 / 16 GB RAM**. Xem [M10_ANTIGRAVITY_FILMMAKING_SPEC.md](docs/M10_ANTIGRAVITY_FILMMAKING_SPEC.md) và [THIRD_PARTY_LICENSES_MANIFEST.md](docs/THIRD_PARTY_LICENSES_MANIFEST.md). |
| **M10.2 — Captions, Preview, Scene Review & Final Render Gate** | **`ACCEPTED`** | Hoàn tất 5 checkpoints: Backend Captions v2 (`CaptionStyleSpec`, `line_break_after`, legacy upgrade, proofread invalidation), Remotion Caption Preview (`captionLayout.ts`, `CaptionOverlayLayer`, sync workspace), Scene Review & SHA-256 `approvedFingerprint` invalidation, Final Render Gate không thể bypass (đã loại bỏ `allow_unapproved_scenes`, bắt buộc Scene Gate & Caption Gate trên mọi preset bản cuối; giữ `PREVIEW_540P`), và regression tests (Backend 41 passed, Remotion 3/3 passed + typecheck 0 lỗi, Frontend `tsc --noEmit` 0 lỗi). `FREE_ONLY` ($0), không migration/DB thật/`data/`/`storage/`. Còn 11 lỗi TS có sẵn ngoài phạm vi M10.2 khi chạy `npm run build`. Xem [M10_2_ACCEPTANCE_REPORT.md](docs/M10_2_ACCEPTANCE_REPORT.md). |

## Yêu cầu hệ thống (Windows)

- **Windows 10 / 11 (64-bit)**
- **Python 3.12+**
- **Node.js 20+ / 22 LTS**
- **FFmpeg & FFprobe** (tùy chọn cho M0–M1, bắt buộc từ M2 & M7)
- **Gemini API Key** từ [Google AI Studio](https://aistudio.google.com/apikey) (cần để chạy tạo kịch bản AI thật ở M1)

## Cài đặt nhanh trên Windows (PowerShell)

1. Mở PowerShell tại thư mục gốc của dự án (`ai-content-studio`):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-local.ps1
```

Script này sẽ tự động:
- Tạo tệp `.env` từ `.env.example` (nếu chưa có).
- Tạo môi trường ảo `backend\.venv`, cài đặt `backend\requirements.txt` (bao gồm `fastapi`, `sqlalchemy`, `alembic`, `google-genai`).
- Chạy `alembic upgrade head` để khởi tạo SQLite database (WAL mode + foreign keys) tại `data\ai_content_studio.db`.
- Cài đặt dependencies frontend tại `frontend\node_modules`.

2. Cấu hình Gemini API Key (chỉ ở backend):
   Mở tệp `.env` ở thư mục gốc dự án và điền khóa của bạn:

```env
GEMINI_API_KEY=your_real_gemini_api_key_here
GEMINI_TEXT_MODEL=gemini-3.1-flash-lite
GEMINI_IMAGE_MODEL=gemini-3.1-flash-lite-image
GEMINI_TTS_MODEL=gemini-3.8-flash-tts
```

> **Gói Google AI Pro & Google Flow:** Quyền lợi **Google AI Pro** chạy trên web (`https://labs.google/fx/tools/flow`) tách biệt hoàn toàn với Gemini API Billing. AI Content Studio đặt **Google Flow Bridge** (`GoogleFlowManualProvider`) làm luồng tạo video mặc định (human-in-the-loop, **0 USD phí API**, không automation/cookie injection) và khóa mặc định các Video API trả phí (`Veo`/`Kling`) trong Cài đặt để tránh phát sinh hóa đơn ngoài ý muốn.

> **Bảo mật:** Khóa API chỉ được đọc bởi FastAPI backend, không bao giờ gửi xuống trình duyệt, không lưu trong frontend bundle, không ghi vào log và `.env` đã được loại trừ trong `.gitignore`.

## Khởi động ứng dụng cục bộ

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
```

Sau khi chạy:
- **Giao diện ứng dụng:** http://127.0.0.1:5173
- **Backend API & Swagger Docs:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

Để chạy thủ công từng tiến trình:
```powershell
# Terminal 1 — Backend
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Background Worker (hàng đợi SQLite)
cd backend
.\.venv\Scripts\python.exe -m app.worker.runner

# Terminal 3 — Frontend
cd frontend
npm.cmd run dev
```

## Kiểm thử & Xác minh

Chạy toàn bộ kiểm thử tự động (Alembic migration + `pytest` backend + `tsc` & `vite build` frontend):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-tests.ps1
```

Chạy smoke test thật với Gemini API (chỉ chạy khi bạn chủ động bật và đã cấu hình `GEMINI_API_KEY`):

```powershell
cd backend
$env:RUN_LIVE_GEMINI_SMOKE="1"
.\.venv\Scripts\pytest.exe -m live_gemini -v
```

## Cấu trúc thư mục chính

- `backend/` — FastAPI app, SQLAlchemy 2.x models, Alembic migrations, `google-genai` provider adapter, persistent worker, `pytest`.
- `frontend/` — React 18 + TypeScript + Vite + Tailwind CSS theo Obsidian Suite design system với đầy đủ 16 routes + Studio MV Hoạt Hình Phẳng (M10.3).
- `remotion/` — Động cơ dựng & render video thực tế: SVG 2D Motion Graphics, Three.js 2D-in-3D Filmmaking (M10–M10.2), Flat Vector Music Video Engine (M10.3), và Multi-Style Visual Diversity Engine (M10.4: 2.5D Layered Parallax, Premium 3D Cartoon Studio & 13-control Look-Dev).
- `scripts/` — Script PowerShell cài đặt, khởi động và kiểm thử trên Windows.
- `.kiro/` & `docs/` — Tài liệu Steering, Specs và Kế hoạch triển khai tổng thể.
- `design/` — Bộ ảnh tham chiếu Stitch, prototype HTML và tài liệu Design System.
- `data/` & `storage/` — Dữ liệu SQLite và thư mục lưu trữ tài nguyên cục bộ (tự động tạo, không commit vào Git).
