# AI Content Studio — Kế hoạch triển khai tổng thể

> Phiên bản tài liệu: 1.0  
> Cơ sở thiết kế: bộ export Google Stitch do người dùng cung cấp, gồm 16 màn hình, 16 prototype HTML và design system Obsidian Suite.  
> Mục tiêu: ứng dụng cá nhân chạy local trên Windows, giao diện tiếng Việt, dùng AI cloud qua API khi cần.

## 1. Tầm nhìn sản phẩm

AI Content Studio là phần mềm sáng tạo nội dung và sản xuất video cá nhân. Người dùng không chỉ tạo video từ đầu mà còn có thể đưa các video tham khảo (TikTok, YouTube hoặc file video) vào hệ thống, phân tích cách làm video, tích lũy kỹ thuật sáng tạo vào một thư viện cá nhân và tái sử dụng những kỹ thuật đó khi tạo nội dung mới.

Sản phẩm có ba nhóm năng lực:

1. **Sáng tạo nội dung:** nhập chủ đề → nghiên cứu → outline → kịch bản → duyệt.
2. **Học từ video tham khảo:** URL/file → phân tích video → báo cáo → trích xuất kỹ thuật → lưu vào kho kiến thức sáng tạo.
3. **Sản xuất video:** storyboard → ảnh tham chiếu → video từng cảnh → audio → hậu kỳ → xuất MP4.

Hai loại sản phẩm sáng tạo được hỗ trợ:

- **Knowledge & Experience:** video chia sẻ kiến thức, kinh nghiệm, giải thích, documentary, daily vlog hoặc storytelling.
- **AI Film & Story:** phim AI, phim ngắn, hoạt hình, câu chuyện nhiều cảnh và nhiều nhân vật.

### Nguyên tắc sản phẩm

- Ưu tiên chất lượng hình ảnh, âm thanh và câu chuyện hơn tốc độ tạo hàng loạt.
- AI tự động hóa phần nghiên cứu, phân tích, viết, chia cảnh và hậu kỳ có thể tự động hóa; người dùng giữ quyền duyệt các quyết định ảnh hưởng lớn đến chất lượng.
- Không huấn luyện lại model ở MVP. “AI học từ video” nghĩa là phân tích và lưu tri thức có cấu trúc, sau đó truy xuất để hỗ trợ tác vụ mới (RAG/knowledge retrieval), không phải tự fine-tune model.
- Một cảnh có thể có nhiều take; người dùng chọn take tốt nhất. Không tự chọn take đầu tiên.
- Mọi generation đắt tiền đều cần xem chi phí ước tính và xác nhận trước khi chạy.
- UI mặc định hoàn toàn bằng tiếng Việt; tên công nghệ như Gemini, Veo, Kling, FFmpeg, TikTok, YouTube giữ nguyên.

## 2. Thiết kế Stitch đã nhận và kiểm kê

### 2.1. Bộ tài liệu hiện có

ZIP đã được kiểm tra và có:

- 16 màn hình `screen.png` (Dashboard 1440×1071; các màn hình còn lại chủ yếu 1280px chiều rộng).
- 16 file `code.html` là prototype HTML tham chiếu.
- `ai_content_studio_design_system.md` mô tả hệ thống thiết kế Obsidian Suite.
- 9 ảnh asset dùng chung sau khi loại trùng.

Danh sách màn hình:

| Screen ID | Màn hình | Yêu cầu chức năng chính |
|---|---|---|
| `dashboard` | Tổng quan | Lối tắt tạo nội dung/phim, dự án/video gần đây, tác vụ, usage, hoạt động |
| `knowledge-studio` | Studio kiến thức | Nhập chủ đề, cấu hình nội dung, outline/script, nguồn, giọng đọc, duyệt |
| `ai-film-studio` | Studio phim AI | Ý tưởng phim, thể loại, kịch bản nhiều cảnh, nhân vật, thiết lập điện ảnh |
| `projects` | Dự án | Danh sách, lọc, trạng thái và panel chi tiết |
| `storyboard-studio` | Studio phân cảnh | Scene list/grid, preview, thông tin shot, tạo lại khung hình/tạo video |
| `visual-studio` | Studio hình ảnh | Ảnh tham chiếu, prompt, biến thể, lịch sử, upscale nếu provider hỗ trợ |
| `generation-center` | Trung tâm tạo nội dung | Hàng đợi, trạng thái, cancel/retry, log và hiệu suất |
| `video-library` | Thư viện video | Video đã render, preview, lọc, thông số và xuất |
| `ai-providers` | Nhà cung cấp AI | Provider, model, cấu hình, test kết nối, định tuyến |
| `usage-costs` | Mức sử dụng & chi phí | Usage theo provider/job/project, ngân sách và cảnh báo |
| `settings` | Cài đặt | Hồ sơ local, ngôn ngữ, timezone, render defaults, lưu trữ, bảo mật |
| `video-reference-lab` | Phòng lab phân tích video tham khảo | Nhập link/upload, cấu hình phạm vi phân tích, tiến trình |
| `video-analysis-report` | Báo cáo phân tích video | Tổng quan, kịch bản, hình ảnh, âm thanh, dựng phim, timeline, insights, DNA phong cách |
| `creative-knowledge-base` | Kho kiến thức sáng tạo | Tìm kiếm, lọc, style cards, nguồn và bộ sưu tập |
| `knowledge-detail` | Chi tiết kiến thức | Tóm tắt, kỹ thuật, đặc trưng hình ảnh/âm thanh/storytelling, ví dụ và prompt |
| `create-from-learned-knowledge` | Tạo nội dung từ kiến thức đã học | Chủ đề mới, chọn phong cách, chọn kỹ thuật, originality settings |

Chi tiết source folder và đường dẫn file nằm trong `design/REFERENCE_MANIFEST.md`.

### 2.2. Design system phải tuân thủ

Nguồn chuẩn: `design/ai_content_studio_design_system.md`.

**Màu sắc**

| Token | Mã màu |
|---|---|
| Background | `#101216` |
| Sidebar | `#15191F` |
| Panel | `#1B2028` |
| Elevated | `#232A34` |
| Border | `#303846` |
| Primary text | `#F3F5F8` |
| Muted text | `#9AA4B2` |
| Primary violet | `#8B7CFF` |
| Secondary cyan | `#55B8C8` |
| Success | `#47C992` |
| Warning | `#E19E29` |
| Error | `#FF5449` |

**Typography**

- Mulish: display/headings.
- Instrument Sans: body, labels, controls.
- Source Code Pro: timecode, duration, resolution, model ID, metrics.
- Material Symbols Outlined: icon set trong prototype. Khi code production có thể map sang icon package tương ứng nhưng phải giữ phong cách nhất quán.

**Layout & shape**

- Sidebar tham chiếu rộng 240px.
- Top utility bar tham chiếu cao 56px.
- Spacing theo nhịp 4px/8px; page margin 28px; section gap 32px.
- Radius: 6px compact controls, 8px buttons, 12px panels/cards, 16px hero cards.
- Border 1px và tonal surfaces; hạn chế shadow nặng.
- Motion nhanh, có mục đích; không dùng animation trang trí liên tục.

**Ngôn ngữ**

UI 100% tiếng Việt. Thuật ngữ chuyên môn có thể giữ nguyên nếu phổ biến (Hook, Storyboard, Scene, Prompt, Render, Timeline, B-roll, Color Grading) nhưng phải dùng nhất quán. Các tên category/style đang hiển thị tiếng Anh trong mockup phải được Việt hóa trên UI, ví dụ: `Cinematic Daily Vlog` → `Vlog điện ảnh đời thường`; `Documentary` → `Phim tài liệu`; `Storytelling` → `Kể chuyện`; `Educational Videos` → `Video giáo dục`; `Fast-paced Editing` → `Dựng nhịp nhanh`; `Minimalist Videos` → `Video tối giản`; `Emotional Storytelling` → `Kể chuyện cảm xúc`; `Camera Movement` → `Chuyển động máy quay`; `Color Grading` → `Chỉnh màu`; `Sound Design` → `Thiết kế âm thanh`. Có thể lưu slug/tên gốc làm metadata nội bộ, nhưng label giao diện phải là tiếng Việt.

### 2.3. Cách dùng file Stitch

- `design/references/screens/*.png` là chuẩn trực quan để so sánh screenshot.
- `design/prototypes/*.html` là prototype HTML/Tailwind để tham khảo cấu trúc, nội dung, kích thước và asset; không phải code production.
- HTML export hiện dùng Tailwind CDN, Google Fonts và Material Symbols từ CDN. Không copy nguyên trang HTML vào app React. Chuyển thành component React/TypeScript, token CSS và route thực.
- Ảnh `design/assets/*` là asset deduplicate để prototype tham chiếu.
- Khi prototype có dữ liệu mẫu, phải thay bằng dữ liệu thật hoặc empty/loading/error state; không để số demo xuất hiện như usage thật.

### 2.4. Điểm mockup cần điều chỉnh khi triển khai

1. **Usage & Costs:** các số credit, USD, hóa đơn, mua credit, Enterprise và thẻ thanh toán trong mockup là dữ liệu minh họa. Ứng dụng cá nhân không cần billing/checkout. Thay bằng số liệu usage thực tế từ provider, ước tính chi phí, ngân sách người dùng tự đặt và nhật ký.
2. **AI Providers:** các tên model/region trong ảnh chỉ là nội dung thiết kế mẫu. Không hardcode model ID, latency hay trạng thái đã kết nối. Lấy model từ cấu hình/provider docs hoặc cho người dùng nhập; hiển thị trạng thái chưa cấu hình khi chưa có credential.
3. **Google Flow:** không mặc định có API công khai để backend gọi Flow. Tích hợp bằng quy trình handoff/import: export prompt/reference assets, người dùng tạo trong Flow, tải media hoặc export project rồi import lại.
4. **Render 4K/upscale:** phân biệt độ phân giải nguồn AI với độ phân giải file đầu ra. FFmpeg upscale không tạo thêm chi tiết thật. Chỉ hiện preset mà pipeline thực tế hỗ trợ và ghi rõ khi upscale.
5. **Profile/account:** app single-user local, không cần SaaS authentication, subscription hoặc đổi mật khẩu cloud. Có thể cung cấp app lock tùy chọn về sau.
6. **Creator/video counts:** số lượng, tên dự án, trạng thái tác vụ và ngày tháng trong Stitch chỉ là seed/demo. Dashboard phải query database.
7. **TikTok/YouTube URL:** URL có thể hiển thị embed/metadata nhưng không bảo đảm lấy được media/transcript. Luồng phân tích đáng tin cậy nhất là upload file video người dùng có quyền sử dụng.

## 3. Luồng người dùng chính

### 3.1. Từ chủ đề đến video kiến thức

1. Người dùng tạo project Knowledge.
2. Nhập chủ đề, đối tượng, nền tảng, thời lượng, ngôn ngữ, tone, phong cách.
3. AI nghiên cứu/tổng hợp; mỗi claim cần phân biệt nguồn, suy luận và ý kiến.
4. AI sinh content brief, outline, Hook, narration script, CTA và source list.
5. Người dùng chỉnh sửa, regenerate từng đoạn và lưu version.
6. Người dùng duyệt script.
7. AI sinh storyboard; người dùng duyệt scene.
8. Visual Studio tạo/chọn keyframe và ảnh tham chiếu.
9. Video Provider tạo các take; người dùng xem và chọn.
10. Tạo TTS/voice, music/SFX hợp lệ, subtitle.
11. FFmpeg dựng timeline và render.
12. Người dùng duyệt final, export MP4 và caption.

### 3.2. Từ video tham khảo đến kho kiến thức sáng tạo

1. Người dùng nhập URL TikTok/YouTube hoặc upload file.
2. Với URL: kiểm tra nền tảng, lấy metadata/embed nếu API chính thức cho phép. Nếu không có file media có thể phân tích, yêu cầu upload file hoặc cung cấp transcript/keyframes.
3. Với file: probe metadata bằng FFprobe, kiểm tra thời lượng/codec, trích audio, lấy transcript và sample frames/scene segments.
4. Gemini multimodal phân tích video theo từng đoạn và timestamp.
5. Tạo Video Analysis Report gồm: overview, hook, storytelling, visual, editing, audio, subtitles, timeline, điểm mạnh/yếu, bài học và mức độ tin cậy.
6. Người dùng xác nhận các insight muốn lưu.
7. Hệ thống chuyển insight thành Creative Techniques và Style Profile có liên kết tới video nguồn, timestamp và keyframe minh chứng.
8. Lưu vào Creative Knowledge Base/Collection.

### 3.3. Dùng kiến thức đã học để tạo video mới

1. Người dùng nhập chủ đề mới.
2. Chọn một hoặc nhiều style/technique đã lưu.
3. Chọn phạm vi áp dụng: cách quay, dựng, hình ảnh, storytelling, âm thanh hoặc toàn bộ.
4. Knowledge Retriever truy xuất các technique phù hợp, cùng ví dụ/nguồn.
5. AI tạo content brief, script và storyboard nguyên bản.
6. AI giải thích technique nào đã được áp dụng ở scene nào.
7. Người dùng duyệt và tiếp tục production pipeline.

### 3.4. AI Film

1. Nhập ý tưởng/cốt truyện.
2. Tạo Story Bible, Character Bible, Location Bible và Visual Bible.
3. Người dùng duyệt nhân vật/bối cảnh.
4. AI sinh screenplay và storyboard nhiều cảnh.
5. Tạo reference images/keyframes.
6. Tạo nhiều takes cho scene; giữ consistency qua reference assets.
7. Tạo dialogue, voice, ambience, music và SFX.
8. Dựng, kiểm tra và render phim.

## 4. Video Reference Lab & Creative Memory — yêu cầu chi tiết

### 4.1. Nguồn đầu vào

- Local file: MP4, MOV, WebM tùy FFmpeg hỗ trợ; validate file type/size và quyền truy cập.
- TikTok URL: dùng official embed/oEmbed cho metadata/player khi phù hợp; không coi oEmbed là nguồn file MP4.
- YouTube URL: hỗ trợ metadata/embed qua cơ chế/API chính thức; không giả định luôn có transcript hoặc quyền tải media.
- User-provided transcript, subtitle SRT/VTT và keyframe images là fallback.

**Không triển khai:** scraping, cookie extraction, bypass DRM/anti-bot, private APIs, tải video trái điều khoản hoặc không có quyền sử dụng. Nếu cần phân tích sâu, hướng dẫn người dùng tải lên video mà họ sở hữu hoặc có quyền phân tích.

### 4.2. Phân tích đa phương thức

Các bước:

1. Media probe: duration, fps, dimensions, codec, audio stream.
2. Audio extraction và transcript/timestamp.
3. Scene/shot segmentation: FFmpeg scene detection kết hợp sampling theo thời lượng và thay đổi nội dung.
4. Keyframe extraction: đại diện từng cảnh, không gửi mọi frame nếu không cần.
5. Multimodal reasoning: gửi video/clip/keyframes/audio tới provider theo giới hạn hiện hành.
6. Structured report: kết quả JSON/Pydantic, mỗi insight có evidence/timestamp khi có thể.
7. Confidence labeling: `observed`, `inferred`, `unknown`; tránh bịa retention/views hoặc dữ liệu analytics.
8. Human review: người dùng chọn insight nào sẽ lưu.

### 4.3. Creative Knowledge Base

Không lưu một đoạn “style prompt” chung chung. Mỗi Knowledge Item nên có:

- Tên và mô tả phong cách.
- Category/tags.
- Video nguồn và attribution.
- Scene/timestamp evidence.
- Camera technique.
- Shot composition.
- Camera movement.
- Lighting.
- Color grading.
- Editing rhythm/pacing.
- Transition technique.
- Storytelling pattern.
- Audio/music/SFX pattern.
- Subtitle/text treatment.
- Reusable prompt fragments.
- Do/Don't notes.
- User rating/approval.
- Created/updated timestamps.

Một Style Collection có thể tổng hợp nhiều video và nhiều Creative Technique. Một video có thể đóng góp vào nhiều style; một style có thể có nhiều video nguồn.

### 4.4. RAG/knowledge retrieval

MVP:
- SQLite FTS5 full-text search cho tên, mô tả, tags, technique và notes.
- Filter theo category, media type, technique và user rating.
- Retrieval theo topic + selected styles + scene requirement.
- Trả về nguồn và evidence cho AI context.

Giai đoạn sau mới cân nhắc embeddings/vector index nếu keyword/FTS không đủ. Không cần fine-tune model. Không lưu embedding vào SQLite nếu chưa có chiến lược truy vấn/backup phù hợp.

### 4.5. Nguyên tắc nguyên bản và bản quyền

- Học kỹ thuật tổng quát, không sao chép nguyên văn lời thoại, caption hoặc kịch bản.
- Không clone nhân vật, gương mặt, logo, âm nhạc hoặc các cảnh đặc trưng được bảo hộ khi không có quyền.
- Ghi nguồn tham khảo và phạm vi được người dùng cung cấp.
- AI tạo kịch bản mới, không tái dựng y hệt video nguồn.
- Dữ liệu tham khảo chỉ sử dụng trong thư viện cá nhân; không công khai/chia sẻ tự động.

## 5. Kiến trúc kỹ thuật đề xuất

### 5.1. Stack

| Lớp | Công nghệ |
|---|---|
| UI | React + TypeScript + Vite |
| UI styling | Tailwind CSS + component primitives (shadcn/ui nếu phù hợp) |
| Backend | Python 3.12+ + FastAPI |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Migration | Alembic |
| Local DB | SQLite, WAL mode, foreign keys |
| Full-text retrieval | SQLite FTS5 |
| AI SDK | Google Gen AI SDK for Python (`google-genai`) |
| Media tooling | FFmpeg + FFprobe |
| Image utilities | Pillow |
| Background execution | Worker process + persistent DB-backed jobs table |
| Local storage | Filesystem theo project/asset ID |
| Tests | pytest, HTTPX, frontend test tooling |

Không cần Redis/Kafka/Microservices cho local single-user MVP. Worker chạy process riêng để job tồn tại sau restart. Cần transaction/locking an toàn khi claim job SQLite.

### 5.2. Sơ đồ kiến trúc

```mermaid
flowchart TD
  UI[React Desktop UI] --> API[FastAPI]
  API --> APP[Application Services]
  APP --> DB[(SQLite + FTS5)]
  APP --> FS[Local Media Storage]
  APP --> Q[(Persistent Job Queue)]
  Q --> W[Python Worker]
  W --> TEXT[Gemini Text / Research Provider]
  W --> IMG[Image Provider]
  W --> VID[Video Provider Adapters]
  W --> AUD[TTS / Audio Provider]
  W --> MEDIA[FFmpeg / FFprobe]
  VID --> FLOW[Flow Manual Handoff / Import]
  W --> DB
  W --> FS
  UI -->|poll / SSE| API
```

### 5.3. Provider abstraction

Tách interfaces:

- `TextGenerationProvider`
- `ResearchProvider`
- `ImageGenerationProvider`
- `VideoGenerationProvider`
- `AudioGenerationProvider`
- `TranscriptionProvider` (optional, có thể dùng Gemini multimodal ban đầu)

Mỗi adapter có capability declaration, model config, request validation, async job lifecycle, polling, download, timeout, retry, error normalization và usage metadata.

Provider có thể gồm:

- Gemini text/reasoning.
- Gemini image.
- Google video API model thực sự được cấp quyền.
- Kling API nếu user cấu hình credential.
- Gemini TTS hoặc Google Cloud Text-to-Speech.
- Flow manual handoff/import.
- FFmpeg local renderer.

**Không hardcode model ID từ mockup.** Các tên model, region, API endpoint, pricing và availability phải được Kiro xác minh trên tài liệu chính thức tại thời điểm code. Lưu cấu hình theo provider và model; không để business logic phụ thuộc model cụ thể.

**Flow:** thiết kế như manual handoff/import cho đến khi có API công khai, chính thức và được xác minh. Google Flow có khả năng xuất dữ liệu dự án/media, gồm prompt, generation settings, assets, characters/scenes và edit history; nên chuẩn bị importer có thể nâng cấp, không giả định có thể gọi Flow bằng API backend.

### 5.4. Local storage layout

```text
storage/
  projects/{project_id}/
    source/
    scripts/
    research/
    references/
    keyframes/
    images/
    videos/
    audio/
    subtitles/
    renders/
    thumbnails/
  reference-library/{reference_video_id}/
    original/
    audio/
    transcript/
    keyframes/
    analysis/
  backups/
```

Database lưu relative paths, MIME, byte size, SHA-256, duration, dimensions, provenance và created_at. Tránh absolute path hardcode; hỗ trợ relocate storage root. File upload cần giới hạn, sanitize tên file và không thực thi file upload.

## 6. Database domain model

Các entity chính (Kiro có thể điều chỉnh sau khi tạo ERD):

### Project & creation

- `Project`: id, title, project_type (`KNOWLEDGE`, `AI_FILM`), status, description, platform, aspect_ratio, target_duration, language, created_at, updated_at.
- `CreativeBrief`: project_id, topic, audience, category, tone, narrative_mode, desired_style, constraints.
- `ResearchSource`: project_id hoặc analysis_id, title, URL, publisher, retrieved_at, excerpt, source_type, verification_status.
- `Script`: project_id, current_version_id, approval_status.
- `ScriptVersion`: script_id, version_no, structured_sections JSON, full_text, generation_metadata, created_at.
- `StoryBible`, `Character`, `Location`, `VisualBible`.
- `Storyboard`, `Scene`, `SceneVersion`.

### Reference & creative memory

- `ReferenceVideo`: platform, source_url, external_id, title, creator_name, description, embed_html, local_media_asset_id, duration, resolution, rights_note, ingest_status.
- `VideoTranscript`: reference_video_id, language, full_text, provider, status.
- `TranscriptSegment`: start_ms, end_ms, text, speaker.
- `VideoAnalysis`: reference_video_id, model/provider, analysis_version, overview JSON, confidence, status.
- `VideoAnalysisSegment`: start_ms, end_ms, description, narration, visual, camera, editing, audio, evidence JSON.
- `Keyframe`: reference_video_id, segment_id, timestamp_ms, asset_id, image_hash.
- `CreativeTechnique`: name, category, explanation, when_to_use, do_dont, prompt_fragment, tags, evidence references.
- `CreativeInsight`: analysis_id, technique_id nullable, finding, type (`OBSERVED`, `INFERRED`, `UNKNOWN`), confidence, evidence timestamps.
- `StyleCollection`: name, summary, category, cover_asset_id, user_notes.
- `StyleCollectionTechnique`: collection_id, technique_id, weight/priority, usage_notes.
- `StyleSource`: collection_id, reference_video_id, source_role/notes.
- `ContentStyleApplication`: project_id, collection_id/technique_id, applied_to_scene_id, explanation.

### Generation & assets

- `Asset`: id, media_type, relative_path, mime_type, size_bytes, sha256, width, height, duration_ms, metadata JSON.
- `AssetRelation`: source_asset_id, target_type/id, relation_type.
- `GenerationJob`: job_type, provider, model, input JSON, status, progress, provider_task_id, retry_count, error, cost_estimate, actual_usage, timestamps.
- `GenerationTake`: scene_id, job_id, asset_id, prompt, provider/model, take_index, user_rating, selected.
- `Approval`: target_type/id, state, user_note, created_at.
- `AudioAsset`, `RenderJob`, `RenderOutput`.
- `ProviderConfig`: provider, capability, enabled, model preferences, endpoint/region non-secret config, credential_ref (never plain-text in UI logs).
- `UsageLedger`: job_id, provider, model, usage units, estimated_cost, actual_cost, currency, source_of_price, recorded_at.
- `JobEvent`: job_id, event_type, message, payload JSON, timestamp.

Có thể dùng JSON column cho dữ liệu provider-specific, nhưng field lõi phải query/index được. Tất cả thời gian lưu UTC; UI hiển thị Asia/Ho_Chi_Minh.

## 7. Workflow states

### Content Project

`DRAFT → RESEARCHING → SCRIPT_REVIEW → SCRIPT_APPROVED → STORYBOARD_REVIEW → STORYBOARD_APPROVED → VISUAL_REVIEW → VISUAL_APPROVED → VIDEO_GENERATION → TAKE_REVIEW → AUDIO_PRODUCTION → EDITING → FINAL_REVIEW → COMPLETED`

Có các trạng thái ngoại lệ `FAILED`, `CANCELLED`, `PAUSED`. Chuyển trạng thái bằng application service có validation; không cho frontend set state tùy ý.

### Reference Analysis

`IMPORTED → MEDIA_VALIDATION → EXTRACTING → TRANSCRIBING → KEYFRAME_EXTRACTION → ANALYZING → REPORT_REVIEW → SAVING_KNOWLEDGE → COMPLETED`

Nếu chỉ có URL/embed metadata mà không có media: trạng thái `NEEDS_MEDIA_UPLOAD` hoặc `PARTIAL_ANALYSIS`, không giả báo cáo phân tích đầy đủ.

### Background Job

`PENDING → QUEUED → RUNNING → WAITING_PROVIDER → SUCCEEDED / FAILED / CANCELLED`

Job phải idempotent khi có thể, có retry backoff và kiểm tra trạng thái provider trước khi submit lại các job có chi phí.

## 8. API contract đề xuất

Dùng prefix `/api/v1`. Có thể điều chỉnh nhưng giữ trách nhiệm endpoint rõ ràng.

### Projects & Knowledge

- `GET /projects`
- `POST /projects`
- `GET /projects/{id}`
- `PATCH /projects/{id}`
- `DELETE /projects/{id}` (soft delete hoặc confirmation)
- `POST /projects/{id}/research`
- `POST /projects/{id}/generate-script`
- `GET /projects/{id}/script`
- `PATCH /projects/{id}/script`
- `POST /projects/{id}/script/versions`
- `POST /projects/{id}/approve-script`

### Reference Lab

- `POST /references/urls` (parse/metadata/embed; không hứa tải media)
- `POST /references/uploads` (multipart upload)
- `GET /references`
- `GET /references/{id}`
- `POST /references/{id}/analyze`
- `GET /references/{id}/analysis`
- `GET /references/{id}/timeline`
- `POST /references/{id}/approve-insights`

### Creative Memory

- `GET /knowledge/styles`
- `POST /knowledge/styles`
- `GET /knowledge/styles/{id}`
- `PATCH /knowledge/styles/{id}`
- `POST /knowledge/styles/{id}/techniques`
- `GET /knowledge/search?q=...`
- `POST /knowledge/compare`
- `POST /knowledge/apply-to-project`

### Jobs & usage

- `GET /jobs`
- `GET /jobs/{id}`
- `POST /jobs/{id}/cancel`
- `POST /jobs/{id}/retry` (guarded)
- `GET /usage/summary`
- `GET /usage/ledger`

Frontend có thể dùng polling ban đầu; SSE bổ sung khi ổn định.

## 9. Cost, provider and quality controls

- Hiển thị chi phí ước tính trước khi tạo image/video/audio.
- Nếu không xác định được pricing, ghi `Chưa xác định`, không hiển thị số giả.
- Có monthly user budget, warning threshold, max takes/scene, max retry, max concurrency, max job cost.
- Không tự động tạo nhiều take nếu user chưa bật và xác nhận.
- Không tự gửi content lên TikTok khi chưa duyệt.
- `Usage & Costs` là theo dõi chi phí cá nhân, không cần payment gateway, hóa đơn subscription, mua credit hoặc nút nâng Enterprise.
- `Quality Manager` đưa ra cảnh báo về artifacts, thiếu scene, độ dài audio, phụ đề, aspect ratio và consistency; kết quả là hỗ trợ ra quyết định, không được tự tuyên bố video “đạt 96% chất lượng” nếu không có phép đo định nghĩa rõ.

## 10. Roadmap và tiêu chí nghiệm thu

### M0 — Foundation + Design System

- Inspect workspace; khởi tạo repo nếu trống.
- Tạo backend/frontend, database/migrations, local storage, worker skeleton.
- Cài design tokens và app shell dựa đúng 16 Stitch screens.
- Tạo routes cho 16 màn hình; màn chưa triển khai nghiệp vụ phải ghi rõ trạng thái chưa sẵn sàng.
- Run scripts trên Windows.

**Acceptance:** frontend/backend chạy local; mọi route hiện đúng shell; không lỗi build/typecheck; layout đối chiếu screenshot ở 1440×900 và 1280×900.

### M1 — Knowledge Studio (topic → script)

- Create/edit/list project.
- Cấu hình chủ đề/audience/platform/duration/tone.
- Gemini text provider thật khi cấu hình API key.
- Generate brief/outline/script structured.
- Research source/claim status nếu provider hỗ trợ; nếu không, nêu giới hạn.
- Script editor, versioning, approval.

**Acceptance:** nhập chủ đề, gọi model thật, xem/sửa/lưu/duyệt; restart app vẫn mở lại được project. Mock chỉ dùng test.

### M2 — Video Reference Lab: upload-first

- Upload file, probe, validate, preview.
- Extract audio/keyframes/scene segments.
- Transcript hoặc multimodal analysis theo model capability.
- Report JSON, timeline, evidence timestamps, confidence flags.
- Progress/status/cancel/retry.

**Acceptance:** upload video hợp lệ, AI phân tích media thật, hiển thị report/timeline; lỗi provider/file thể hiện rõ; không tạo kết quả giả.

### M3 — Creative Knowledge Base

- Approve insights.
- Create/edit style collections.
- Link source videos, segments, keyframes, technique tags.
- Search/filter bằng SQLite FTS5.
- Knowledge Detail screen.

**Acceptance:** một video phân tích tạo ra nhiều technique có nguồn minh chứng; người dùng tìm kiếm và mở lại được.

### M4 — Apply Learned Knowledge

- Nhập chủ đề mới.
- Chọn một hoặc nhiều collections/techniques.
- Retrieval chọn đúng kiến thức liên quan.
- Sinh original brief/script/storyboard proposal.
- Giải thích technique được áp dụng ở đâu và nguồn nào.

**Acceptance:** tạo script mới từ knowledge base mà không sao chép nguyên văn video gốc.

### M5 — Storyboard + Visual Studio

- Script → scenes/shots.
- Edit/reorder/approve scenes.
- Character/Visual Bible, asset references.
- Image provider, multi-candidate, select/reject/regenerate.

**Acceptance:** mỗi scene lưu đủ prompt/reference; ảnh được lưu local và liên kết đúng scene.

### M6 — Video Generation + Flow handoff

- Provider adapters đã xác minh.
- Tạo nhiều takes có giới hạn.
- Track provider task, import output, preview/compare/select.
- Flow export package/import workflow.

**Acceptance:** ít nhất một provider API tạo video thực tế được cấu hình; Flow manual handoff hoạt động mà không scraping.

### M7 — Audio & Rendering

- TTS provider.
- Voice preview và sửa transcript.
- Subtitle SRT/ASS.
- FFmpeg timeline/render presets.
- Export MP4 và project assets.

**Acceptance:** tạo video có hình, voice, subtitle và audio mix; đồng bộ và thông số output được báo cáo.

### M8 — AI Film Studio

- Story Bible, Character Bible, Location/Visual Bible.
- Multi-scene story and character consistency references.
- Dialogues/voice profiles.
- Multi-scene rendering/export.

**Acceptance:** hoàn tất một phim ngắn nhiều cảnh, có asset provenance và project có thể mở lại.

### M9 — Reliability & Windows packaging

- Backup/restore.
- Packaging/local launcher.
- Logs/diagnostics.
- Full regression tests.
- Documentation.

**Acceptance:** clean install trên Windows theo README và chạy được không cần IDE.

## 11. Testing strategy

- Unit tests cho domain, state transitions, prompt builders, validators, cost estimator.
- Integration tests với fake provider và temporary DB/storage.
- Provider contract tests với mocked HTTP; không tiêu API credits trong CI.
- Explicit opt-in smoke tests cho tài khoản provider thật.
- Frontend component tests, typecheck và production build.
- E2E cho: project → script → approval; upload → analysis report → save insight → style collection → create new script.
- Media test fixtures ngắn, có quyền sử dụng.

## 12. Definition of Done

Một task chỉ hoàn tất khi:

- Code đã triển khai, không phải placeholder.
- Có xử lý loading, empty, success và error.
- Có validation server-side.
- Dữ liệu quan trọng được lưu bền vững.
- Có test phù hợp.
- UI giữ đúng design system và tiếng Việt.
- Tài liệu được cập nhật.
- Không có secret trong source control.

## 13. Nguồn kỹ thuật chính thức cần kiểm tra tại thời điểm triển khai

Các API/model thay đổi nhanh; Kiro phải xác minh endpoint, model ID, region, quota, pricing và quyền truy cập trước khi code provider:

- Gemini API documentation: https://ai.google.dev/gemini-api/docs
- Gemini API video understanding: https://ai.google.dev/gemini-api/docs/video
- Gemini API video generation: https://ai.google.dev/gemini-api/docs/video-generation
- Google Flow export help: https://support.google.com/flow/answer/17571126
- Google Flow project/assets help: https://support.google.com/flow/answer/16935308
- TikTok Embed Player / oEmbed: https://developers.tiktok.com/doc/embed-videos/
- TikTok Display API: https://developers.tiktok.com/doc/display-api-overview/
- Google Cloud Text-to-Speech voices: https://cloud.google.com/text-to-speech/docs/list-voices-and-types
- Kling official developer platform: https://app.klingai.com/global/dev

Không coi danh sách link này là xác nhận mọi tính năng đều có thể dùng trong tài khoản/region hiện tại. Phải kiểm tra từng API.
