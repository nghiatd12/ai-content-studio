# M10.3 Implementation Plan — `FLAT_VECTOR_MUSIC_VIDEO` Hardening, M10.2 Gate Alignment & RTX 3050 Readiness

> **Trạng thái:** `DRAFT — CHỜ NGƯỜI DÙNG PHÊ DUYỆT` (Read-Only Audit; chưa triển khai code M10.3)
> **Nguồn tham chiếu chính thức:** `docs/M10_3_FLAT_VECTOR_MV_SPEC.md`, `.kiro/specs/ai-content-studio/tasks.md`, `docs/M10_2_ACCEPTANCE_REPORT.md`

---

## 1. Objective & Scope

### Tên chính thức & Mục tiêu từ Roadmap
Theo `docs/M10_3_FLAT_VECTOR_MV_SPEC.md` và `.kiro/specs/ai-content-studio/tasks.md`, **M10.3** là **`FLAT_VECTOR_MUSIC_VIDEO` Engine** — chế độ sản xuất MV hoạt hình phẳng 2D vector + kinetic typography tiếng Việt độc lập, hỗ trợ xuất thích ứng cả **Ngang (`1920×1080 @ 30 FPS`)** và **Dọc (`1080×1920 @ 30 FPS`)** cục bộ với chi phí `$0` (`FREE_ONLY`).

### Lưu ý quan trọng về hiện trạng (không suy đoán)
Khảo sát read-only cho thấy **nền tảng cơ bản của M10.3 đã tồn tại trong repo từ đợt trước** (`flat_vector_mv_service.py`, `FlatVectorMusicVideoPanel.tsx`, `remotion/src/composition/flat_vector/*`, `test_flat_vector_mv_m10_3.py`, 4 file blueprint trong `docs/reference_blueprints/flat_vector_mv/`). Tuy nhiên, **chưa được chuẩn hóa theo các tiêu chuẩn bảo mật/kiểm duyệt vừa nghiệm thu ở M10.2** và còn tồn tại các khoảng trống kỹ thuật thực tế bên dưới.

> **Điểm cần người dùng xác nhận:** Tài liệu này lập kế hoạch dựa trên đặc tả M10.3 chính thức hiện có (`FLAT_VECTOR_MUSIC_VIDEO` — tập trung đồng bộ M10.2 Gate, kiểm thử Remotion, tối ưu phần cứng RTX 3050 4GB VRAM / 16GB RAM và sửa lỗi TS trong phạm vi M10.3). Nếu người dùng có định nghĩa M10.3 khác (ví dụ một tính năng mới ngoài `FLAT_VECTOR_MUSIC_VIDEO`), cần chỉ rõ trước khi triển khai.

### Phạm vi (In-Scope)
1. Đồng bộ **Scene Review & SHA-256 `approvedFingerprint`** cho các phân cảnh `FLAT_VECTOR_MV` (không ghi đè `scene.renderer` thành `THREE_2D_IN_3D`).
2. Áp dụng **Final Render Gate không thể bypass** cho `render_flat_vector_dual_aspect` trên các bản xuất cuối `1920×1080` và `1080×1920` (giữ `render_preview_first` / 540p cho phép xem trước khi chưa duyệt).
3. Đồng bộ cơ chế FFmpeg PATH + cấu hình `REMOTION_CONCURRENCY` an toàn cho **RTX 3050 Laptop GPU 4GB VRAM / 16GB RAM** (tuần tự, giới hạn concurrency 1–2).
4. Bổ sung unit test Remotion cho `remotion/src/composition/flat_vector/*` (hiện đang 0 test) và test backend cho Final Render Gate của M10.3.
5. Xử lý lỗi TypeScript `TS2322` tại `frontend/src/components/flat_vector/FlatVectorMusicVideoPanel.tsx:918` *(nếu người dùng phê duyệt sửa trong phạm vi M10.3)*.

### Ngoài phạm vi (Out-of-Scope)
- Không thay đổi M0–M9, M10.1, M10.2 (trừ mở rộng an toàn tương thích ngược của `scene_review_service.py` để hỗ trợ renderer `FLAT_VECTOR_MV`).
- Không tạo/chạy Alembic migration mới, không sửa DB thật, không chạm `data/` và `storage/`.
- Không sửa 10 lỗi TypeScript còn lại thuộc các module ngoài M10.3 (`explainer_2d`, `remotion`, `visual_diversity`, `horror_studio`, `horror_2d_v5*`).
- Không bật API trả phí, không gọi Gemini/Veo/Lyria/ElevenLabs/Mureka.

---

## 2. Current State Audit (Read-Only)

### Đã có trong codebase
| Thành phần | File hiện có | Trạng thái |
|---|---|---|
| Spec & Blueprints | `docs/M10_3_FLAT_VECTOR_MV_SPEC.md`, `docs/reference_blueprints/flat_vector_mv/` (4 files) | Đã có đủ 4 file nguyên tắc (zero copyrighted asset copy). |
| Backend Service | `backend/app/services/flat_vector_mv_service.py` (1,129 dòng) | Đã có catalog (8 màu, 14 SVG assets, 9 layouts, 11 typography, 8 transitions), sinh composition 16:9 & 9:16 thích ứng, lưu Creative Memory preset, render tuần tự 540p / 16:9 / 9:16. |
| Backend API | `backend/app/api/v1/filmmaking.py` (4 endpoints `/filmmaking/flat-vector/catalog`, `/flat-vector/generate-composition`, `/flat-vector/save-style-preset`, `/flat-vector/render-dual-aspect`) | Đã khai báo và nối router. |
| Remotion Engine | `remotion/src/composition/flat_vector/` (`types.ts`, `FlatVectorAssets.tsx`, `FlatVectorSceneStage.tsx`, `GraphicTransitions.tsx`, `KineticTypography.tsx`, `index.ts`) | Đã có, biên dịch `tsc --noEmit` 0 lỗi. |
| Frontend UI | `frontend/src/components/flat_vector/FlatVectorMusicVideoPanel.tsx` (948 dòng) | Đã có đủ 8 phần và live `@remotion/player` 16:9 / 9:16. |
| Backend Tests | `backend/tests/test_flat_vector_mv_m10_3.py` (2 tests) | Mới kiểm thử catalog, preset, adaptive geometry và preview 540p. |

### Khoảng trống & Vấn đề kỹ thuật phát hiện
1. **Lỗ hổng Final Render Gate ở M10.3 (`flat_vector_mv_service.py:1007-1129`):**
   - `render_flat_vector_dual_aspect` cho phép render bản cuối `1920×1080` và `1080×1920` mà **không kiểm tra `evaluate_scene_review_gate`**.
   - Nếu project chưa có `MotionComposition` ở chế độ `FLAT_VECTOR_MUSIC_VIDEO`, hàm còn tự động gọi `generate_flat_vector_composition` rồi render thẳng bản cuối 1080p khi chưa có bất kỳ duyệt cảnh nào.
2. **Xung đột renderer khi duyệt cảnh (`scene_review_service.py:339-340`):**
   - `review_and_update_scene` luôn ép `scene.renderer = "THREE_2D_IN_3D"`. Nếu người dùng duyệt một cảnh `FLAT_VECTOR_MV`, renderer của cảnh sẽ bị ghi đè sai sang `THREE_2D_IN_3D`.
3. **Thiếu tích hợp Caption/Lyrics Gate cho bản cuối M10.3:**
   - `render_flat_vector_dual_aspect` truyền `caption_track=None` vào `run_render_qa_checks`. Cần chốt rõ chính sách: `FLAT_VECTOR_MUSIC_VIDEO` dùng `lyrics_cues` trực tiếp (không cần `CaptionTrack`), hay yêu cầu duyệt lời bài hát / `CaptionTrack` nếu có.
4. **Cấu hình FFmpeg & Concurrency chưa đồng bộ (`flat_vector_mv_service.py:870-883`):**
   - Hardcode `concurrency=2` và chưa đọc `detect_ffmpeg()` để đưa thư mục FFmpeg vào `PATH` như `remotion_service.py` (dễ lỗi khi FFmpeg không nằm ở `%LOCALAPPDATA%\Programs\ffmpeg\bin`).
5. **Thiếu unit test Remotion cho `flat_vector/`:**
   - `remotion/tests/` hiện chưa có test nào cho `flat_vector/` (adaptive layout, Vietnamese typography sizing, transitions).
6. **Lỗi build Frontend trong chính `FlatVectorMusicVideoPanel.tsx:918`:**
   - Lỗi `TS2322` (`FC<MotionCompositionProps>` không gán được cho `LooseComponentType<Record<string, unknown>>` của `@remotion/player`).

---

## 3. Architecture & Data Flow

```text
[Frontend: FlatVectorMusicVideoPanel]
   ├── GET  /api/v1/filmmaking/flat-vector/catalog
   ├── POST /api/v1/projects/{id}/flat-vector/save-style-preset   --> StyleBlueprint (Creative Memory, JSON + MD)
   ├── POST /api/v1/projects/{id}/flat-vector/generate-composition --> MotionComposition (production_mode=FLAT_VECTOR_MUSIC_VIDEO)
   ├── PATCH /api/v1/projects/{id}/filmmaking/scenes/{sid}/review  --> Scene Review + SHA-256 approvedFingerprint (giữ nguyên renderer=FLAT_VECTOR_MV)
   └── POST /api/v1/projects/{id}/flat-vector/render-dual-aspect
          ├── Preview (540p @ 15fps): cho phép khi cảnh chưa duyệt
          └── Final (1920×1080 / 1080×1920):
                 ├── Gate 1: Yêu cầu MotionComposition FLAT_VECTOR_MUSIC_VIDEO đã tồn tại (không auto-generate bản cuối)
                 ├── Gate 2: evaluate_scene_review_gate(base_comp) == True (mọi cảnh APPROVED + khớp fingerprint)
                 ├── Gate 3 (tùy quyết định): Caption/Lyrics approval check
                 └── Render tuần tự (16:9 rồi 9:16, REMOTION_CONCURRENCY<=2, FFmpeg PATH từ detect_ffmpeg())
                        └── Remotion Headless Chromium (Pure SVG, 0 WebGL VRAM) --> MP4 + FFprobe + QA Report
```

### Phụ thuộc vào M10.1 & M10.2
- **Từ M10.1:** Chính sách `FREE_ONLY` & `cost_guard` (không gọi provider trả phí), hạ tầng FFmpeg/FFprobe cục bộ, Music Studio provenance (`PROVIDER_SYNCED` / `AUDIO_ANALYSIS_DRAFT` / `USER_EDITED`).
- **Từ M10.2:** `scene_review_service.py` (`compute_scene_approval_fingerprint`, `evaluate_scene_review_gate`, `review_and_update_scene`), `remotion_service.py` (`save_motion_composition` giữ/xóa approval theo từng cảnh), chuẩn Final Render Gate không bypass.

---

## 4. Files Expected to Change (dự kiến khi được duyệt)

1. `backend/app/services/scene_review_service.py` — Bảo toàn `scene.renderer` (không ép `THREE_2D_IN_3D` khi cảnh là `FLAT_VECTOR_MV`), hỗ trợ fingerprint đồng nhất cho `flat_vector_scene`.
2. `backend/app/services/flat_vector_mv_service.py` — Bổ sung Final Render Gate (non-bypassable) cho `render_horizontal_16_9` / `render_vertical_9_16`, dùng `detect_ffmpeg()` + `REMOTION_CONCURRENCY` an toàn RTX 3050.
3. `backend/tests/test_flat_vector_mv_m10_3.py` — Mở rộng test cho Scene Review trên `FLAT_VECTOR_MV`, approval invalidation, Final Render Gate (chặn 16:9/9:16 khi chưa duyệt, cho phép 540p preview), và regression.
4. `remotion/tests/m10_3_flat_vector_mv.test.ts` *(mới)* — Unit test cho các pure helper của `remotion/src/composition/flat_vector/` (typography safe sizing, palettes, transitions, adaptive geometry).
5. `frontend/src/components/flat_vector/FlatVectorMusicVideoPanel.tsx` *(chỉ nếu người dùng duyệt)* — Sửa lỗi `TS2322` tại dòng 918 và hiển thị trạng thái duyệt cảnh / gate trước khi xuất bản cuối.

---

## 5. Implementation Checkpoints

1. **Checkpoint 1 — Renderer-Safe Scene Review & Fingerprint Alignment:**
   - Sửa `review_and_update_scene` giữ nguyên `scene.renderer` cho `FLAT_VECTOR_MV`; đảm bảo `compute_scene_approval_fingerprint` và `save_motion_composition` phát hiện đúng thay đổi trên `flat_vector_scene`.
2. **Checkpoint 2 — Non-Bypassable Final Render Gate for Dual-Aspect MV:**
   - Cấm auto-generate + render thẳng bản cuối 1080p trong `render_flat_vector_dual_aspect`.
   - Bắt buộc `evaluate_scene_review_gate` cho `render_horizontal_16_9` và `render_vertical_9_16`; giữ `render_preview_first` (540p) hoạt động khi cảnh chưa duyệt.
   - Bổ sung `detect_ffmpeg()` PATH injection + giới hạn `REMOTION_CONCURRENCY` mặc định `1`–`2`.
3. **Checkpoint 3 — Remotion Unit Tests (`m10_3_flat_vector_mv.test.ts`):**
   - Kiểm thử các logic thuần của `flat_vector/` với `node --test`, đảm bảo `remotion: npm run typecheck` 0 lỗi.
4. **Checkpoint 4 — Frontend Scope Fix (tùy phê duyệt):**
   - Sửa `TS2322` tại `FlatVectorMusicVideoPanel.tsx:918` (không đụng 10 lỗi ở module khác) và hiển thị cảnh báo Gate trong UI.
5. **Checkpoint 5 — Regression & Acceptance Verification:**
   - Chạy toàn bộ pytest M10.2 + M10.3 + M10 + FREE_ONLY trên SQLite tạm, Remotion typecheck + tests, Frontend `npx tsc --noEmit`, lập `docs/M10_3_ACCEPTANCE_REPORT.md`.

---

## 6. API / Schema Changes

- **Không cần breaking change API.** Giữ nguyên 4 endpoint hiện có trong `backend/app/api/v1/filmmaking.py`:
  - `GET /api/v1/filmmaking/flat-vector/catalog`
  - `POST /api/v1/projects/{project_id}/flat-vector/generate-composition`
  - `POST /api/v1/projects/{project_id}/flat-vector/save-style-preset`
  - `POST /api/v1/projects/{project_id}/flat-vector/render-dual-aspect`
- **Thay đổi hành vi có chủ đích trên `/flat-vector/render-dual-aspect`:**
  - Trả HTTP `400` nếu yêu cầu `render_horizontal_16_9=True` hoặc `render_vertical_9_16=True` khi chưa có composition `FLAT_VECTOR_MUSIC_VIDEO` hoặc còn cảnh chưa `APPROVED` / fingerprint không hợp lệ.
  - Không thêm bất kỳ cờ bypass nào vào `FlatVectorDualAspectRenderRequest`.

---

## 7. Database Impact

- **Cần migration hay không:** **KHÔNG.**
- Toàn bộ dữ liệu `FLAT_VECTOR_MUSIC_VIDEO` đã được lưu trong các bảng/cột hiện có (`motion_compositions.composition_json`, `style_blueprints`, `render_outputs`, `assets`) từ các migration trước `0013`.
- Tuyệt đối không chạy `alembic upgrade` trên DB thật, không chỉnh sửa schema DB.

---

## 8. FREE_ONLY / Cost Guard

- Audit hiện tại xác nhận `flat_vector_mv_service.py` có **0 tham chiếu** đến Gemini API, Veo, Lyria, ElevenLabs, Mureka, Kling hoặc bất kỳ HTTP client trả phí nào.
- M10.3 vận hành 100% cục bộ (Pure SVG + CSS + Remotion Headless Chromium + FFmpeg/FFprobe + Librosa DSP): **chi phí `$0`**.
- Giữ nguyên toàn bộ guard trong `backend/app/providers/cost_guard.py` và kiểm chứng bằng `tests/test_free_only_gemini_guard.py`.

---

## 9. Regression & Acceptance Tests

1. **Backend (`pytest`, SQLite tạm):**
   - `tests/test_flat_vector_mv_m10_3.py`:
     - Catalog đủ 8 màu, 14 SVG assets, 9 layouts, 11 typography, 8 transitions, 2 tỷ lệ `16:9` & `9:16`.
     - Creative Memory save/retrieve preset.
     - Adaptive geometry 16:9 ≠ 9:16 (không crop).
     - Scene Review trên `FLAT_VECTOR_MV` giữ nguyên `renderer == "FLAT_VECTOR_MV"`, tạo và kiểm tra `approvedFingerprint`.
     - Sửa `flat_vector_scene` hủy approval cảnh bị sửa, giữ nguyên cảnh không đổi.
     - Final render `16:9` / `9:16` bị chặn (`400`) khi cảnh `PENDING`, `NEEDS_REVISION`, hoặc approval cũ/hết hạn; không có cờ bypass.
     - `render_preview_first=True` (540p) vẫn chạy thành công khi cảnh chưa duyệt.
   - Regression bắt buộc: `test_m10_2_caption_backend.py`, `test_m10_2_scene_review_and_render_gate.py`, `test_filmmaking_pipeline_m10.py`, `test_free_only_gemini_guard.py`, `test_audio_singing_narration.py`.
2. **Remotion:**
   - `npm run typecheck` (`tsc --noEmit`) → 0 lỗi.
   - `node --test tests/m10_2_caption_preview.test.ts tests/m10_3_flat_vector_mv.test.ts` → 100% pass.
3. **Frontend:**
   - `npx tsc --noEmit` → 0 lỗi.

---

## 10. Risks & Rollback Plan

| Rủi ro | Mức độ | Biện pháp giảm thiểu |
|---|---|---|
| **RTX 3050 Laptop (4GB VRAM, 16GB RAM) quá tải khi render 2 bản 1080p** | Trung bình | Pure SVG không dùng WebGL Three.js (áp lực VRAM rất thấp); bắt buộc render **tuần tự** (540p → 16:9 → 9:16), giới hạn `REMOTION_CONCURRENCY` từ env (mặc định `1`–`2`), luôn dọn `_fv_tmp_*` trong `finally`. |
| **Ảnh hưởng M0–M9 hoặc M10.2** | Thấp | Chỉ mở rộng `scene_review_service.py` theo hướng bảo toàn `scene.renderer` hiện có (khi là `FLAT_VECTOR_MV`, không ép `THREE_2D_IN_3D`; các cảnh khác giữ hành vi cũ). |
| **Test cũ `test_flat_vector_mv_m10_3.py` bị ảnh hưởng bởi Gate** | Thấp | Test cũ chỉ gọi `render_preview_first=True, render_horizontal_16_9=False, render_vertical_9_16=False` nên tương thích 100%. |
| **Rollback Plan** | — | Vì không có migration DB và chỉ sửa các file service/test/UI cục bộ thuộc M10.3, có thể hoàn tác sạch từng file trong danh sách mục 4 mà không ảnh hưởng dữ liệu hay M0–M10.2. |

---

## 11. Definition of Done

- [ ] `review_and_update_scene` hỗ trợ `FLAT_VECTOR_MV` an toàn (không ghi đè renderer) và cấp/kiểm tra `approvedFingerprint`.
- [ ] `render_flat_vector_dual_aspect` áp dụng Final Render Gate không thể bypass cho cả `1920×1080` và `1080×1920`; `PREVIEW_540P` vẫn xem trước được khi chưa duyệt.
- [ ] FFmpeg PATH và `REMOTION_CONCURRENCY` an toàn cho RTX 3050 4GB VRAM / 16GB RAM.
- [ ] Toàn bộ test M10.3 + regression M10.2 + M10 + FREE_ONLY + Remotion tests pass 100%.
- [ ] Không tạo migration, không chạm DB thật, `data/`, `storage/`, `FREE_ONLY` ($0), không commit/push.
- [ ] Có `docs/M10_3_ACCEPTANCE_REPORT.md` đầy đủ bằng chứng kiểm thử.

---

## 12. Những quyết định cần người dùng phê duyệt trước khi code

1. **Xác nhận phạm vi M10.3:** Đồng ý mục tiêu M10.3 là **chuẩn hóa & siết Gate cho `FLAT_VECTOR_MUSIC_VIDEO`** (dựa trên đặc tả `docs/M10_3_FLAT_VECTOR_MV_SPEC.md` đã có sẵn trong repo), hay người dùng muốn định nghĩa một phạm vi M10.3 khác?
2. **Chính sách Lyrics / Captions cho Final Render của `FLAT_VECTOR_MUSIC_VIDEO`:**
   - *Phương án A (Đề xuất):* `FLAT_VECTOR_MUSIC_VIDEO` hiển thị trực tiếp `lyrics_cues` trên từng phân cảnh (đã được bảo vệ bởi `approvedFingerprint` của từng cảnh), nên chỉ bắt buộc **Scene Review Gate** cho bản cuối 16:9 & 9:16 (trừ khi bật `CaptionTrack` riêng).
   - *Phương án B:* Yêu cầu thêm một cờ duyệt `lyrics_approved` riêng biệt trước khi render bản cuối 16:9 & 9:16.
3. **Lỗi `TS2322` tại `FlatVectorMusicVideoPanel.tsx:918`:** Có cho phép sửa riêng lỗi `TS2322` trong `FlatVectorMusicVideoPanel.tsx` (thuộc phạm vi M10.3) trong đợt triển khai M10.3 không, hay giữ nguyên toàn bộ 11 lỗi TS cũ để xử lý ở một task dọn build riêng?
4. **Ngưỡng `REMOTION_CONCURRENCY` mặc định cho M10.3 trên RTX 3050 (4GB VRAM, 16GB RAM):** Chọn mặc định `2` (nhanh hơn cho Pure SVG, không dùng WebGL) hay `1` (bảo thủ RAM tối đa)?
