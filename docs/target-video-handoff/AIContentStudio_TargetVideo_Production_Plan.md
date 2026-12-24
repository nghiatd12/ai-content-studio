# AI Content Studio — Target Video Production Plan

**Mục tiêu:** Nâng cấp AI Content Studio để sản xuất được hai nhóm video tham chiếu do người dùng cung cấp: (A) hoạt hình 2D giải thích quy trình và (B) hoạt hình 3D cách điệu kể chuyện/giải thích.  
**Định hướng:** Không train model riêng ở giai đoạn này. Dùng AI để viết, lập kế hoạch hình ảnh và hỗ trợ tạo tài nguyên; dùng SVG/React/Remotion cho 2D và Three.js/React Three Fiber/Remotion cho 3D; dùng FFmpeg cho xử lý media cuối.

---

## 1. Tóm tắt phân tích hai video tham chiếu

Hai video không thuộc cùng một phong cách sản xuất. Không nên cố tạo một template duy nhất cho cả hai.

### Reference A — 2D Process Explainer

**Nội dung nhìn thấy:** Video hoạt hình dọc mô tả quy trình ở nông trại/ao nuôi. Có các nhãn như phần sản phẩm, cá, ao, tảo/oxy và các bước chăm sóc. Một phần hình ảnh trình bày kiểu mặt cắt/cutaway để cho thấy phần trên mặt đất và phần bên dưới nước/đất.

**Đặc trưng hình ảnh:**
- Minh họa 2D dạng vector/cartoon, đường viền đậm và hình khối đơn giản.
- Bảng màu sáng, dễ phân biệt: xanh trời, xanh lá, nâu đất, xanh nước, vàng/cam cho tiêu đề.
- Một bối cảnh chính có thể được tái sử dụng, nhưng các đối tượng và trạng thái trong bối cảnh thay đổi theo lời thuyết minh.
- Các nhãn tiêu đề lớn ở vùng trên, chữ màu nổi có viền/đổ bóng.
- Phụ đề karaoke hoặc highlight theo từng cụm từ gần vùng dưới.
- Dùng mũi tên, nhãn, biểu tượng, vật thể và cutaway để giải thích quan hệ nguyên nhân–kết quả.
- Phù hợp với nội dung kiến thức, quy trình, hướng dẫn, nông nghiệp, khoa học phổ thông và giải thích khái niệm.

**Điểm cần học ở cấp độ kỹ thuật:** Tính dễ hiểu của bố cục, cách đồng bộ lời nói với đối tượng đang được giải thích, khả năng giữ lại cùng một bối cảnh nhưng cập nhật các trạng thái/đối tượng qua từng bước.

### Reference B — Stylized 3D Storytelling / Explainer

**Nội dung nhìn thấy:** Video kể chuyện bằng nhân vật 3D cách điệu, có các hình ảnh ẩn dụ phóng đại (ví dụ kích thước cơ thể/vật thể rất lớn so với môi trường), nhân vật trong bối cảnh làng/xóm, các cảnh cận, góc nhìn từ trên cao và cảnh đêm/ánh sáng lửa.

**Đặc trưng hình ảnh:**
- Nhân vật 3D hoạt hình, tỷ lệ được cách điệu, không theo photorealism.
- Có hành động rõ ràng và hình ảnh ẩn dụ để minh họa lời kể.
- Thay đổi shot: toàn cảnh, trung cảnh, cận mặt/cận vật thể, góc overhead và góc thấp.
- Có thay đổi thời gian trong ngày, môi trường và ánh sáng để tạo diễn biến.
- Một số cảnh dùng sơ đồ/infographic 3D hoặc đồ họa phủ lên bối cảnh.
- Phụ đề chữ trắng đậm, viền tối, đôi lúc dùng màu nhấn.
- Phù hợp với storytelling, lịch sử, tình huống giả định, kiến thức đời sống, khoa học và nội dung có hình ảnh ẩn dụ.

**Điểm cần học ở cấp độ kỹ thuật:** Đạo diễn shot theo nội dung, giữ nhân vật nhất quán, phối hợp hành động–camera–bối cảnh, sử dụng tỷ lệ phóng đại và hình ảnh ẩn dụ có mục đích.

### 1.3. Thông số file tham chiếu

| Thuộc tính | Reference A | Reference B |
|---|---:|---:|
| Thời lượng | 77.3 giây | 128.48 giây |
| Khung hình | 576 × 1024 | 576 × 1024 |
| Tỷ lệ | 9:16 | 9:16 |
| FPS | 30 | 30 |
| Video codec | H.264 | H.264 |
| Audio codec | AAC stereo | AAC stereo |
| Sample rate | 44.1 kHz | 44.1 kHz |

**Quan trọng:** Hai file tải lên có độ phân giải 576×1024 và có dấu hiệu là bản đã nén từ nền tảng mạng xã hội. Đây không nhất thiết là độ phân giải master gốc của người sáng tạo. Không lấy bitrate của các bản tải xuống này làm chuẩn chất lượng sản xuất.

**Mục tiêu xuất của AI Content Studio:**
- Video dọc: 1080×1920, 30 FPS, H.264, AAC stereo.
- Master chất lượng cao: ưu tiên CRF 18–21 hoặc bitrate phù hợp nội dung; kiểm tra kích thước file và chất lượng thực tế.
- Preview: 540p/720p để giảm thời gian render trên máy hiện tại.
- Có thể bổ sung 16:9 sau khi hai pipeline 9:16 ổn định.

---

## 2. Quyết định kiến trúc: hai production engine riêng

Không gom hai phong cách vào một template. Xây hai chế độ chuyên biệt nhưng dùng chung nền tảng.

### Engine A — `EXPLAINER_2D`

Dành cho video giải thích quy trình, kiến thức, hướng dẫn và infographic hoạt họa.

**Công nghệ:**
- React + SVG cho hình minh họa vector.
- Remotion cho timeline, hoạt họa, caption và render.
- Framer Motion chỉ dùng khi phù hợp với preview UI; hoạt họa render phải dựa trên frame/time của Remotion.
- FFmpeg cho audio, encode và kiểm tra media.

**Các component cần có:**
- `ExplainerCanvas`
- `LayeredEnvironment2D`
- `CutawaySection`
- `AnimatedCharacter2D`
- `AnimatedObject2D`
- `ProcessArrow`
- `CalloutLabel`
- `StepNumber`
- `KineticTitle`
- `WordHighlightCaption`
- `DiagramOverlay`
- `CauseEffectConnector`

**Khả năng:**
- Bối cảnh duy trì xuyên suốt nhưng trạng thái vật thể thay đổi theo từng scene.
- Mặt cắt ao/đất/cơ thể/máy móc hoặc sơ đồ lớp.
- Mũi tên, nhãn, đường dẫn và điểm nhấn.
- Đối tượng di chuyển độc lập theo layer.
- Tiêu đề/nhãn lớn, phụ đề theo cụm từ.
- Thay đổi palette theo từng phần mà không phá vỡ style bible.

### Engine B — `STYLIZED_3D_STORY`

Dành cho video kể chuyện, giả lập tình huống và giải thích bằng bối cảnh/nhân vật 3D cách điệu.

**Công nghệ:**
- Three.js hoặc React Three Fiber cho scene 3D.
- GLB/glTF cho model và animation asset.
- Remotion làm timeline/composition và xuất video.
- FFmpeg cho encode và hậu kỳ.

**Các component/hệ thống cần có:**
- `SceneWorld3D`
- `CharacterRig`
- `CharacterActionController`
- `EnvironmentPreset`
- `CameraDirector`
- `ShotComposer`
- `PropController`
- `LightingPreset`
- `AtmosphereLayer`
- `ScaleMetaphorController`
- `DiagramOverlay3D`
- `SubtitleOverlay`

**Khả năng:**
- Character Bible và consistency reference.
- Animation clip có sẵn: idle, walk, run, sit, point, hold, turn, react.
- Shot đa dạng: establishing wide, medium, close-up, extreme close-up, overhead, low-angle, tracking, dolly-in/out.
- Environment theo thời gian: day, sunset, night, fire-lit, indoor.
- Hình ảnh ẩn dụ phóng đại có chủ đích.
- Kết hợp đồ họa/sơ đồ 2D phủ lên scene 3D.

**Giới hạn phần cứng:** Máy hiện tại của người dùng có Intel UHD Graphics 730 và RAM 16 GB, không có NVIDIA GPU được nhận diện. Không thiết kế workflow bắt buộc render GPU nặng. Dùng scene low-poly/stylized, texture tối ưu, giới hạn polygon/draw calls, giảm shadow map, render tuần tự và preview độ phân giải thấp. Cho phép import video/ảnh render từ công cụ bên ngoài khi scene 3D vượt khả năng máy.

---

## 3. Workflow sản xuất chung

1. **Nhập chủ đề và mục tiêu video**: chủ đề, khán giả, nền tảng, thời lượng, ngôn ngữ.
2. **Research & Script**: AI tạo brief, luận điểm, lời thuyết minh, CTA và nguồn tham khảo (nếu nội dung cần kiểm chứng).
3. **Chọn production mode**: `EXPLAINER_2D` hoặc `STYLIZED_3D_STORY`; có thể chọn Auto Suggest nhưng người dùng xác nhận.
4. **Creative Direction**: sinh Visual Bible, color palette, typography, character/environment bible và motion language.
5. **Storyboard & Shot Plan**: chia scene có mục đích, lời thoại, thời lượng, hành động, layout, camera, assets, transition.
6. **Asset Planning**: xác định asset có sẵn, cần tạo bằng SVG/code, cần import AI image hoặc cần model 3D.
7. **Keyframe/Asset Review**: hiển thị contact sheet; người dùng duyệt asset quan trọng trước khi render.
8. **Scene Assembly**: tạo scene data có cấu trúc, không hardcode thành video duy nhất.
9. **Audio & Caption**: nhập/thu/TTS voiceover, music, SFX; caption lấy từ transcript và timestamp có provenance.
10. **Preview Render**: render từng scene hoặc toàn bộ video ở 540p/720p.
11. **Quality Review**: kiểm tra text overflow, sai nội dung, thiếu asset, scene lặp, character drift, camera lỗi, audio duration mismatch.
12. **Final Render**: 1080×1920 30 FPS; xuất bản clean master và captioned final.

Mặc định phải có người duyệt script và preview trước final render. Không gọi API trả phí khi `FREE_ONLY=true`.

---

## 4. AI Director và dữ liệu có cấu trúc

AI phải trả về JSON có schema rõ ràng, backend xác thực bằng Pydantic. Không dùng một prompt text dài làm nguồn dữ liệu chính cho renderer.

### Project-level fields

- `project_id`
- `production_mode`: `EXPLAINER_2D | STYLIZED_3D_STORY`
- `aspect_ratio`
- `fps`
- `target_duration_seconds`
- `language`
- `visual_bible_id`
- `audio_mode`
- `approval_status`

### Scene-level fields

- `scene_id`, `scene_index`
- `purpose`: mục tiêu truyền đạt của cảnh
- `duration_seconds`
- `narration_segment`
- `caption_segments`
- `environment_id`
- `character_ids`
- `asset_ids`
- `shot_type`
- `camera_position`, `camera_target`, `camera_motion`
- `character_actions`
- `object_actions`
- `lighting_preset`
- `color_palette`
- `composition_layout`
- `transition_in`, `transition_out`
- `visual_prompt` (chỉ dùng khi cần provider tạo ảnh/video)
- `render_component`

### Caption timing provenance

- `PROVIDER_SYNCED`: timestamp do provider cung cấp.
- `AUDIO_ANALYSIS_DRAFT`: thời gian suy luận từ phân tích audio, cần review.
- `USER_EDITED`: người dùng đã chỉnh.

Không dùng BPM để tự tuyên bố timestamp chính xác đến từng từ. BPM chỉ hỗ trợ beat markers.

---

## 5. Visual Quality và tính đa dạng

### 5.1. Style Bible

Mỗi dự án cần lưu:
- Art direction.
- Palette.
- Outline/line style.
- Material/texture rules.
- Character proportions.
- Environment language.
- Lighting.
- Camera language.
- Caption typography.
- Motion principles.

### 5.2. Scene Diversity Rules

AI Director phải tránh:
- Lặp một góc máy ở nhiều scene liên tiếp.
- Lặp cùng một bố cục nếu nội dung đã đổi.
- Chỉ thay background nhưng giữ nguyên nhân vật đứng yên.
- Dùng zoom toàn khung hình để giả lập hành động.

Mỗi scene phải có một hành động hoặc thay đổi hình ảnh cụ thể. Với video 2D, có thể giữ environment nhưng thay object/state; với video 3D, phải thay shot/action/location theo nhu cầu câu chuyện.

### 5.3. Visual review

Tạo contact sheet và preview cho:
- Keyframes.
- Character poses.
- Environment.
- Scene composition.
- Caption layout.

Cho phép duyệt, thay asset hoặc regenerate riêng scene. Không render lại các scene đã được duyệt nếu không thay đổi dependency.

---

## 6. Creative Memory / Video Reference Lab

Lưu phân tích tham chiếu dưới dạng kiến thức có thể tái sử dụng, không phải bản sao của video.

Mỗi reference lưu:
- Source metadata và quyền sử dụng.
- Scene breakdown + timestamp.
- Shot type và camera movement.
- Visual composition.
- Color palette.
- Caption style.
- Motion patterns.
- Asset categories.
- Audio/caption observations.
- `StyleBlueprint` và các quy tắc rút ra.

Không sao chép watermark, logo, nhân vật, cảnh cụ thể hoặc tài sản có bản quyền. Học các nguyên tắc ở cấp độ khái quát và tạo nội dung/asset nguyên bản.

---

## 7. Audio, narration và captions

Hai video tham chiếu có phụ đề hiển thị theo lời nói. Studio cần hỗ trợ ít nhất:
- Voiceover/narration.
- Background music.
- Sound effects.
- Word/phrase highlight captions.
- Title and callout labels.

Tách voice, music và SFX thành track riêng. Music ducking khi narration xuất hiện. Nếu là video ca nhạc thì dùng `MUSIC_VIDEO` riêng, không dùng TTS thay giọng hát.

Với caption tiếng Việt:
- Lưu transcript gốc.
- Không tự viết lại lời đã duyệt.
- Chia cụm theo ý nghĩa, tránh cụm từ rời rạc.
- Chỉnh timestamp được.
- Hỗ trợ Unicode và font tiếng Việt.
- Kiểm tra dấu, wrap, safe area và clipping.

---

## 8. Lộ trình triển khai đề xuất

### M11.0 — Reference Benchmark & Architecture Audit

- Đọc source hiện tại, M0–M10.x.
- Phân tích các video tham chiếu.
- Tạo `REFERENCE_A_STYLE_BLUEPRINT.md` và `REFERENCE_B_STYLE_BLUEPRINT.md`.
- Xác định component có thể tái sử dụng và phần cần tách engine.
- Không sửa chức năng trước khi audit xong.

**Acceptance:** Có báo cáo kiến trúc, data contract và kế hoạch tasks; không có regression.

### M11.1 — 2D Explainer Engine

- SVG/React asset library.
- Scene layers.
- Cutaway/section view.
- Process arrows/callouts.
- Character/object states.
- Word-highlight captions.
- Scene preview và final render.

**Test project:** Video giải thích một quy trình ao nuôi hoặc một quy trình kỹ thuật bằng hình minh họa mới, không sao chép video tham chiếu.

### M11.2 — Stylized 3D Story Engine

- Three.js/R3F integration phù hợp Remotion hiện tại.
- GLB asset pipeline.
- Character action clips.
- Environment presets.
- Camera Director.
- Lighting/time-of-day presets.
- 2D infographic overlays.

**Test project:** Một câu chuyện giả định có nhân vật, hành động, 4–6 loại shot, thay đổi bối cảnh và một cảnh overhead.

### M11.3 — Visual Development & Asset Library

- Character Bible.
- Environment Bible.
- Style Bible.
- Pose/expression sheets.
- SVG/PNG/GLB asset registry.
- Keyframe candidate review.
- Versioning và source/rights notes.

### M11.4 — Audio/Caption Timing & Story Integration

- Voiceover/music/SFX tracks.
- Transcript review.
- Caption timing editor.
- Phrase/word highlighting.
- Audio ducking.
- Caption safe-area validation.

### M11.5 — Visual QA, Performance & Final Export

- Contact sheets.
- Scene repetition detection/report.
- Text overflow detection.
- Missing asset checks.
- Character/environment consistency checklist.
- Preview render.
- 1080×1920 30 FPS final output.
- CPU/iGPU-friendly sequential rendering.

---

## 9. Acceptance Criteria tổng thể

Ứng dụng chỉ được coi là đạt mục tiêu khi render thành công **hai video mẫu độc lập**:

### Demo A — 2D Process Explainer
- Hoạt hình vector có đường viền và palette nhất quán.
- Có bối cảnh/cutaway giải thích quy trình.
- Vật thể và trạng thái thay đổi đúng lời thuyết minh.
- Nhãn lớn, callout, mũi tên và caption theo lời.
- Không lặp một ảnh tĩnh cho toàn bộ scene.

### Demo B — Stylized 3D Storytelling
- Có nhân vật cách điệu và action rõ ràng.
- Có nhiều shot type khác nhau.
- Có environment và lighting thay đổi theo diễn biến.
- Có hình ảnh ẩn dụ hoặc quy mô phóng đại khi phù hợp.
- Có caption tiếng Việt dễ đọc.

### Technical QA
- 1080×1920, 30 FPS.
- H.264 video + AAC audio.
- Không text clipping.
- Không missing assets.
- Không unexpected black frame/borders.
- Audio không bị cắt trước/sau video.
- Project có thể mở lại và render lại cùng kết quả từ dữ liệu đã lưu.
- FREE_ONLY không gọi provider trả phí.

---

## 10. Quy tắc kỹ thuật và bảo vệ dự án

- Giữ nguyên M0–M10.x đang hoạt động.
- Tạo Git branch hoặc backup trước khi chỉnh sửa lớn.
- Không train model riêng trong giai đoạn này.
- Không tải model local nặng lên máy Intel UHD 730 / RAM 16 GB.
- Ưu tiên SVG, vector, GLB tối ưu và scene 3D nhẹ.
- Dùng low-resolution preview và render tuần tự.
- API keys chỉ ở backend.
- Tách provider API trả phí khỏi `FREE_ONLY`.
- Không giả kết quả AI hoặc chất lượng timestamp.
- Kiểm tra license của repository, model, font và asset trước khi dùng.
- Chỉ đưa số liệu/điểm đánh giá sau khi có phép đo thực tế.

**Định hướng cuối:** AI Content Studio phải có hai engine sản xuất chuyên biệt, dùng chung Creative Director, Creative Memory, Asset Library, Audio/Caption Pipeline và Remotion Renderer. Không cố giải quyết cả hai loại video bằng một template hoặc một model duy nhất.
