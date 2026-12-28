# M10.2 Acceptance Report — Captions, Preview, Scene Review & Final Render Gate

- **Dự án:** `ai-content-studio`
- **Trạng thái nghiệm thu:** `ACCEPTED`
- **Phạm vi:** Milestone `M10.2` (Backend Captions, Remotion Caption Preview, Scene Review & Approval Invalidation, Final Render Gate, Regression Tests)
- **Chính sách chi phí:** `FREE_ONLY` ($0 — không API trả phí, không Cloud Billing)
- **Trạng thái DB / Dữ liệu:** Không tạo migration, không chạm DB thật, không chỉnh sửa/xóa `data/` và `storage/`
- **Trạng thái Git:** Chưa commit / chưa push (đúng yêu cầu)

---

## 1. Tóm tắt kiến trúc & logic đã triển khai

### 1.1. Checkpoint 1 — Backend Captions
- **File:**
  - `backend/app/schemas/filmmaking.py`
  - `backend/app/services/caption_engine_service.py`
  - `backend/tests/test_m10_2_caption_backend.py`
- **Nội dung chính:**
  - Chuẩn hóa Caption Document v2 (`version=2`, `duration_sec`, `words`, `groups`, `style`) với `CaptionStyleSpec` (`position`, `font_family`, `font_size`, `max_chars_per_line`, `max_lines`, `entry_effect`) và `CaptionGroupItem.line_break_after`.
  - Chặn ký tự xuống dòng trực tiếp (`\n`, `\r`) trong `CaptionGroupItem.text`; bắt buộc khai báo điểm ngắt dòng tường minh qua `line_break_after`.
  - Xác thực chặt timeline (không chồng lấn nhóm/từ, không vượt thời lượng, không rỗng, không vượt `max_lines` / `max_chars_per_line`).
  - Giữ tương thích đọc ngược dữ liệu legacy (mảng `words` cũ) và tự nâng cấp lên v2 khi chỉnh sửa.
  - Tự động hủy duyệt (`proofread_status = "DRAFT"`, `transcript_approved = False`) khi có bất kỳ thay đổi nội dung, style, nhóm từ hoặc `timing_source`; chặn vừa sửa vừa duyệt trong cùng một request.

### 1.2. Checkpoint 2 — Remotion Caption Preview
- **File:**
  - `remotion/src/composition/three/types.ts`
  - `remotion/src/composition/three/captionLayout.ts` *(mới)*
  - `remotion/src/composition/three/PostProcessing.tsx`
  - `remotion/src/composition/three/index.ts`
  - `remotion/tests/m10_2_caption_preview.test.ts` *(mới)*
  - `backend/app/services/caption_engine_service.py` (`build_caption_overlay_payload`)
  - `backend/app/services/remotion_service.py` (`get_remotion_workspace`, `_serialize_record`)
  - `frontend/src/types/api.ts`, `frontend/src/api/client.ts`
- **Nội dung chính:**
  - `CaptionOverlayLayer` render theo đúng `CaptionStyleSpec`:
    - Vị trí: `TOP`, `CENTER`, `LOWER_THIRD`, `BOTTOM`.
    - Font: `BE_VIETNAM_PRO`, `SYSTEM_SANS`.
    - Co giãn cỡ chữ an toàn theo tỷ lệ khung hình (`540×960`, `1080×1920`, `1920×1080`) và giới hạn `max_lines`.
    - Hiệu ứng vào: `NONE`, `FADE`, `SLIDE_UP`, `POP`, `TYPEWRITER`.
    - Ngắt dòng tường minh theo `line_break_after` qua `splitCaptionGroupIntoLines`.
  - Đồng bộ `caption_overlay` từ `CaptionTrack` mới nhất vào `GET /api/v1/projects/{project_id}/remotion` để Remotion Player xem trước đúng phụ đề hiện tại.

### 1.3. Checkpoint 3 — Scene Review & Approval Invalidation
- **File:**
  - `backend/app/services/scene_review_service.py`
  - `backend/app/services/remotion_service.py`
- **Nội dung chính:**
  - Bổ sung `compute_scene_approval_fingerprint(scene)` (SHA-256 trên JSON chuẩn hóa `sort_keys=True` của nội dung cảnh, loại trừ `three_scene.reviewStatus` và `three_scene.approvedFingerprint`).
  - Trong `review_and_update_scene`:
    - Luôn xóa `approvedFingerprint` cũ trước khi lưu; chỉ cấp `approvedFingerprint` mới khi kết quả là `reviewStatus == "APPROVED"`.
    - Khi cảnh **đã `APPROVED`** bị sửa (`camera_shot_type`, `character_pose`, `environment_preset`, `action_summary`, `regenerate_variation`):
      - Chặn (`400`) nếu request đồng thời gửi `review_status="APPROVED"`.
      - Tự động hạ về `PENDING` (hoặc `NEEDS_REVISION`), hạ `MotionComposition.approval_status` về `DRAFT`, xóa `approvedFingerprint`, trả `approval_invalidated: true`.
  - Trong `save_motion_composition` (`PUT /api/v1/projects/{project_id}/remotion`):
    - So sánh `_scene_content_signature(sc) == _scene_content_signature(old_sc)` (bỏ qua `reviewStatus` và `approvedFingerprint`).
    - Cảnh **không thay đổi**: giữ nguyên `reviewStatus` và `approvedFingerprint` từ bản lưu cũ.
    - Cảnh **mới hoặc bị thay đổi**: ép `reviewStatus = "PENDING"` và xóa `approvedFingerprint` (ngăn giả mạo trạng thái duyệt qua endpoint lưu composition).

### 1.4. Checkpoint 4 — Final Render Gate (Non-Bypassable)
- **File:**
  - `backend/app/schemas/filmmaking.py` (`DualRenderRequest`)
  - `backend/app/services/caption_engine_service.py` (`execute_dual_filmmaking_render`)
  - `backend/app/services/scene_review_service.py` (`evaluate_scene_review_gate`)
  - `backend/tests/test_m10_2_scene_review_and_render_gate.py` *(mới)*
- **Nội dung chính:**
  - Loại bỏ hoàn toàn `allow_unapproved_scenes` khỏi `DualRenderRequest` và toàn bộ codebase ứng dụng.
  - Với mọi preset bản cuối (`is_final_preset = payload.preset_key != "PREVIEW_540P"`, gồm `TIKTOK_1080P`, `YOUTUBE_1080P`, `HIGH_VERTICAL_1440P`):
    - **Scene Gate bắt buộc:** `evaluate_scene_review_gate(base_comp)` yêu cầu danh sách cảnh không rỗng, mọi cảnh đều `reviewStatus == "APPROVED"`, và `approvedFingerprint` tồn tại khớp chính xác với nội dung hiện tại.
    - **Caption Gate bắt buộc:** Nếu `render_captioned_final=True`, bắt buộc phải có `CaptionTrack` với `proofread_status == "APPROVED"` (không thể vượt qua bằng `allow_unproofread_captions=True`).
    - **iGPU 1440p Guard:** Giữ nguyên cơ chế bảo vệ cho `HIGH_VERTICAL_1440P` trên iGPU không có CUDA.
  - Với `PREVIEW_540P`: vẫn cho phép xem trước khi cảnh chưa được duyệt (`PENDING` / `NEEDS_REVISION`).

---

## 2. Xác nhận không còn đường bypass

| Lớp | Thành phần | Xác nhận |
|---|---|---|
| **API Router** | `POST /api/v1/projects/{project_id}/filmmaking/dual-render` (`backend/app/api/v1/filmmaking.py`) | Không có query parameter; gọi trực tiếp `execute_dual_filmmaking_render`. |
| **Request Schema** | `DualRenderRequest` (`backend/app/schemas/filmmaking.py`) | Không có `allow_unapproved_scenes` (**0 kết quả** trên toàn `backend/app/**` và `frontend/src/**`). |
| **Service** | `execute_dual_filmmaking_render` (`backend/app/services/caption_engine_service.py`) | Không có cờ/fallback bỏ qua Scene Gate hoặc Caption Gate cho preset bản cuối. `allow_unproofread_captions` chỉ còn áp dụng ở nhánh `elif` dành riêng cho `PREVIEW_540P`. |
| **Composition Save** | `save_motion_composition` (`backend/app/services/remotion_service.py`) | Không cho phép tự gán `reviewStatus="APPROVED"` hay `approvedFingerprint` từ payload `PUT /remotion`. |
| **Frontend Client** | `executeDualFilmmakingRender` (`frontend/src/api/client.ts`) | Không có `allow_unapproved_scenes`. Cờ `allow_unproofread_captions?: boolean` cũ bị backend bỏ qua hoàn toàn trên mọi preset bản cuối. |

---

## 3. Bằng chứng kiểm thử thực tế

### 3.1. Backend (`pytest`, chạy trên SQLite tạm — không chạm DB thật)
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest `
  tests/test_m10_2_caption_backend.py `
  tests/test_m10_2_scene_review_and_render_gate.py `
  tests/test_filmmaking_pipeline_m10.py `
  tests/test_free_only_gemini_guard.py -q
```
- **Kết quả:** `41 passed in 38.28s` (exit code `0`).
- Trước đó `tests/test_audio_singing_narration.py` cũng đã chạy pass trong bộ Checkpoint 1 (`15 passed in 47.24s`).
- Các kịch bản gate & invalidation đã được kiểm chứng tự động:
  - Truyền `allow_unapproved_scenes=True` trên `TIKTOK_1080P` / `YOUTUBE_1080P` → **bị chặn (`400`)**.
  - Cảnh `PENDING` → **bị chặn (`400`)**.
  - Cảnh `NEEDS_REVISION` → **bị chặn (`400`)**.
  - Truyền `allow_unproofread_captions=True` khi thiếu caption hoặc caption `DRAFT` trên bản cuối → **bị chặn (`400`)**.
  - Approval cũ bị vô hiệu sau khi sửa nội dung (qua review API, qua `PUT /remotion`, và qua mutate trực tiếp dữ liệu DB) → **bị chặn (`400`)** cho đến khi duyệt lại.
  - Sửa 1 cảnh qua `PUT /remotion` → chỉ cảnh bị sửa hạ về `PENDING`, cảnh không đổi giữ nguyên `APPROVED`.
  - `PREVIEW_540P` khi cảnh `PENDING` / `NEEDS_REVISION` → **vẫn vượt qua gate để xem trước**.

### 3.2. Remotion
```powershell
Set-Location remotion
npm run typecheck
node --test tests/m10_2_caption_preview.test.ts
```
- **Kết quả:** `tsc --noEmit` **0 lỗi**; `m10_2_caption_preview.test.ts` → **3/3 passed**.

### 3.3. Frontend TypeScript
```powershell
Set-Location frontend
npx tsc --noEmit
```
- **Kết quả:** **0 lỗi**.

---

## 4. Danh sách file thay đổi thuộc M10.2 & Trạng thái an toàn

### File sửa đổi (`M`)
1. `backend/app/schemas/filmmaking.py`
2. `backend/app/services/caption_engine_service.py`
3. `backend/app/services/scene_review_service.py`
4. `backend/app/services/remotion_service.py`
5. `remotion/src/composition/three/types.ts`
6. `remotion/src/composition/three/PostProcessing.tsx`
7. `remotion/src/composition/three/index.ts`
8. `frontend/src/types/api.ts`
9. `frontend/src/api/client.ts`

### File mới (`??`)
1. `backend/tests/test_m10_2_caption_backend.py`
2. `backend/tests/test_m10_2_scene_review_and_render_gate.py`
3. `remotion/src/composition/three/captionLayout.ts`
4. `remotion/tests/m10_2_caption_preview.test.ts`
5. `docs/M10_2_ACCEPTANCE_REPORT.md` *(tài liệu này)*

### Kiểm tra vùng được bảo vệ
- `git status --short data storage` → **trống** (không đụng `data/` và `storage/`).
- `backend/alembic/` → **không tạo/sửa migration**.
- Các thay đổi bẩn có sẵn từ trước ngoài M10.2 không bị ghi đè.

---

## 5. Lỗi build tồn tại từ trước (ngoài phạm vi M10.2)

Khi chạy `frontend`: `npm run build` (`tsc -b && vite build`), tồn tại **11 lỗi TypeScript có sẵn từ trước** nằm ngoài phạm vi M10.2 (chưa can thiệp theo ràng buộc phạm vi):

1. **Lỗi `TS2322` (`@remotion/player` `LooseComponentType<Record<string, unknown>>`):**
   - `frontend/src/components/explainer_2d/Explainer2DStudioPanel.tsx:444`
   - `frontend/src/components/flat_vector/FlatVectorMusicVideoPanel.tsx:918`
   - `frontend/src/components/remotion/RemotionStudioPanel.tsx:432`
   - `frontend/src/components/visual_diversity/VisualDiversityStudioPanel.tsx:954`
   - `frontend/src/features/horror_studio/StudioSteps4to6.tsx:235, 368`
   - `frontend/src/features/horror_studio/StudioSteps7to8.tsx:309`
2. **Lỗi `TS6133` (biến/import khai báo nhưng không dùng trong `horror_2d_v5*`):**
   - `remotion/src/composition/horror_2d_v5_1/characters/TuCharacter.tsx:234, 271`
   - `remotion/src/composition/horror_2d_v5_1/m4/M4Film.tsx:8`
   - `remotion/src/composition/horror_2d_v5_fixed/V5FixedVideo.tsx:26`
