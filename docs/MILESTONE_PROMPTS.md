# AI Content Studio — Prompt theo từng Milestone

> Dùng lần lượt sau khi Master Prompt đã được Kiro/Antigravity đọc. Không gửi tất cả milestone cùng lúc. Trước mỗi milestone, yêu cầu agent đọc lại code, Specs, Steering và test hiện tại.

## Cách dùng

1. Gửi `MASTER_PROMPT_KIRO_ANTIGRAVITY.md` một lần để agent hiểu toàn bộ sản phẩm.
2. Cho agent hoàn thành M0 và M1.
3. Chạy app và kiểm tra Acceptance Criteria.
4. Chỉ khi đạt mới gửi prompt milestone tiếp theo.
5. Giữ nguyên thiết kế Stitch; mọi thay đổi UI cần đối chiếu screenshot.

---

## M0 — Foundation, Design System và App Shell

```text
Đọc AIContentStudio_Implementation_Plan.md, Steering Documents, toàn bộ design/references/screens và design/ai_content_studio_design_system.md.

Triển khai chỉ M0: project foundation và application shell.

Yêu cầu:
1. Inspect workspace và giữ nguyên mọi code hiện có.
2. Thiết lập FastAPI, React + TypeScript + Vite, Tailwind và SQLite/Alembic.
3. Tạo cấu hình local, logging, health endpoint, storage root và worker skeleton.
4. Tạo app shell theo Stitch: sidebar, topbar, page container, design tokens, typography, buttons, cards, badges, inputs, empty/loading/error states.
5. Tạo routes cho đủ 16 screens: dashboard, knowledge-studio, ai-film-studio, projects, storyboard-studio, visual-studio, generation-center, video-library, ai-providers, usage-costs, settings, video-reference-lab, video-analysis-report, creative-knowledge-base, knowledge-detail, create-from-learned-knowledge.
6. Mọi nội dung UI tiếng Việt.
7. Trang chưa có business logic phải hiển thị trạng thái “Chưa triển khai”/empty state, không dùng nút giả.
8. Dùng screenshot Stitch làm baseline; không copy HTML tĩnh thành app.
9. Chạy frontend/backend, migration, typecheck, build và tests.
10. Chụp screenshot QA ở kích thước tương đương reference và sửa lỗi layout nổi bật.

Acceptance:
- Chạy được trên Windows qua script PowerShell.
- Backend /health hoạt động.
- Database và Alembic migration chạy được.
- Navigation 16 routes hoạt động.
- UI nhất quán Obsidian Suite, tiếng Việt.
- Frontend build, backend tests pass.
- README cài đặt/chạy app có đủ bước.

Chỉ hoàn tất M0, không code AI production ở milestone này.
```

## M1 — Knowledge Studio: Chủ đề → Kịch bản

```text
Đọc lại domain model và code hiện tại. Triển khai M1 — Knowledge Studio.

Workflow:
Create Project → nhập chủ đề/cấu hình → Generate Brief/Outline/Script bằng Gemini API thật → xem nguồn/cảnh báo → sửa nội dung → lưu version → Approve Script.

Yêu cầu:
1. Project CRUD cơ bản, loại KNOWLEDGE.
2. Form: topic, category, target audience, platform, duration, language, tone, narration style, visual style, additional instructions.
3. Content modes: KNOWLEDGE_BASED, PERSONAL_EXPERIENCE, CREATIVE_STORYTELLING.
4. Tích hợp Gemini qua adapter và google-genai SDK đúng tài liệu tại thời điểm triển khai.
5. Structured output Pydantic: content brief, main message, hook, outline, narration sections, CTA, key takeaways, research sources, fact-check warnings.
6. Không bịa nguồn. Nếu chưa có research provider/search grounding, đánh dấu các claim cần kiểm tra và nêu rõ giới hạn.
7. Script editor hỗ trợ sửa đoạn, rewrite selected section, regenerate hook/ending, shorten/expand, save draft, compare versions, approve.
8. Persist tất cả project/script/version trong SQLite.
9. Lưu generation job và token/usage metadata nếu provider trả về.
10. API key chỉ ở backend; trang Settings hướng dẫn cấu hình.
11. Không có API key thì hiển thị provider chưa cấu hình; mock chỉ trong tests.

Acceptance:
- Tôi nhập một chủ đề và Gemini thật tạo brief + kịch bản.
- Tôi chỉnh sửa, lưu version, duyệt và mở lại được sau restart.
- Lỗi quota/API/network hiển thị rõ, có retry an toàn.
- Tests cover schema, script versioning, approval và provider failures.
```

## M2 — Video Reference Lab: Upload và phân tích video

```text
Triển khai M2 — Video Reference Lab theo screen Stitch `video-reference-lab` và `video-analysis-report`.

Ưu tiên upload file local trước; TikTok/YouTube URL là metadata/embed path, không đảm bảo có media để phân tích.

Yêu cầu:
1. Upload MP4/MOV/WebM với giới hạn file configurable; validate MIME/extension và probe FFprobe.
2. Lưu ReferenceVideo và Asset vào DB/storage; tạo thumbnail.
3. Extract audio; transcript có timestamps bằng provider đã xác minh; nếu provider không có thì hiển thị fallback/partial state.
4. Detect scene change và sample keyframes. Không extract mọi frame một cách lãng phí.
5. Phân tích video bằng model multimodal thực tế, tuân theo giới hạn file/duration/region của provider hiện hành.
6. Báo cáo: overview, hook, story structure, visual style, camera, editing rhythm, audio, subtitles, CTA, strengths/weaknesses và uncertainty.
7. Timeline segment có start_ms/end_ms, transcript, visual summary, technique, evidence keyframe và confidence.
8. Job chạy background, progress, cancellation, retry và resume.
9. Có report review UI và nút lưu insight được chọn.
10. Không suy đoán retention/analytics thực tế nếu video không cung cấp dữ liệu.

Acceptance:
- Upload video fixture có quyền sử dụng, phân tích thật và xem report/timeline.
- Timestamp khớp video gốc trong sai số được ghi rõ.
- File không hợp lệ hoặc provider lỗi có thông báo.
- Không có fake report.
```

## M3 — Creative Knowledge Base: Lưu tri thức sáng tạo

```text
Triển khai M3 — Creative Knowledge Base theo các màn hình `creative-knowledge-base` và `knowledge-detail`.

Yêu cầu:
1. Người dùng chọn insight từ report rồi Save to Knowledge.
2. Tạo CreativeTechnique có category, explanation, when_to_use, do/dont, prompt_fragment, tags.
3. Tạo StyleCollection/Style Profile gom nhiều technique và nhiều video tham khảo.
4. Mọi technique phải giữ provenance: source video, timestamp, keyframe, analysis ID.
5. Hỗ trợ edit, merge, split, archive, tag và user notes.
6. Search/filter/sort bằng SQLite FTS5 + tags + categories.
7. Màn hình Knowledge Detail hiển thị DNA phong cách: editing, camera, lighting, color grading, audio, storytelling, example scenes, reusable prompts và source references.
8. Không tự gom các insight chưa được user duyệt vào style collection.
9. Không tuyên bố model đã được train; đây là structured knowledge + retrieval.

Acceptance:
- Từ một report, tôi lưu được techniques và tạo style collection.
- Mở detail thấy nguồn minh chứng/timestamp.
- Tìm kiếm và filter trả về đúng records.
- Dữ liệu vẫn còn sau restart/backup.
```

## M4 — Create Content from Learned Knowledge

```text
Triển khai M4 — Tạo nội dung từ kiến thức đã học theo screen `create-from-learned-knowledge`.

Yêu cầu:
1. Cho nhập topic, platform, duration, aspect ratio, language, narration style.
2. Cho chọn nhiều StyleCollection/CreativeTechnique.
3. Chọn mức áp dụng: camera, editing, visual style, storytelling, audio, combined.
4. Knowledge Retriever truy xuất technique phù hợp bằng FTS5/tags/category và đính kèm evidence.
5. Gemini tạo content brief, script và đề xuất storyboard mới.
6. Mỗi phần nội dung cần ghi chú technique nào đã ảnh hưởng và nguồn knowledge nào được sử dụng.
7. Có originality guard: không copy nguyên văn transcript/script, không tái dựng đặc trưng nhận diện/nhân vật của video gốc khi không có quyền.
8. Kết quả được lưu thành Project Knowledge bình thường, sau đó đi tiếp M1/M5.

Acceptance:
- Tôi nhập chủ đề mới và chọn style đã lưu; AI dùng các technique đó trong script.
- Report giải thích cách áp dụng.
- Không copy text video nguồn.
- Tôi có thể bỏ/chỉnh từng style trước khi generate.
```

## M5 — Storyboard Studio và Visual Studio

```text
Triển khai M5 — Storyboard + Visual Studio theo Stitch.

Yêu cầu:
1. Chuyển script đã duyệt thành scene list có duration, narration, visual description, shot type, camera angle/movement, subject movement, lighting, composition, mood, image prompt, video prompt.
2. Cho thêm/xóa/sắp xếp scene, edit prompt, split/merge scene, regenerate storyboard và versioning.
3. Character Bible, Location Bible, Visual Bible lưu thành entities/assets liên kết Project.
4. Image Provider adapter gọi model ảnh đã xác minh, hỗ trợ reference images và multiple candidates nếu model cho phép.
5. Người dùng chọn/reject/favorite ảnh. Cảnh đã duyệt không bị overwrite.
6. Lưu prompt, model, provider, parameters, output asset và cost.
7. UI hiển thị reference thumbnails và compare candidates.

Acceptance:
- Tôi tạo storyboard từ script, chỉnh sửa từng scene và duyệt.
- Tạo được ảnh tham chiếu qua provider thật khi có credential.
- Chọn ảnh và mở lại project vẫn còn.
```

## M6 — Video Generation và Flow Handoff

```text
Triển khai M6 — Video Generation quality-first.

Yêu cầu:
1. Tạo Video Provider adapters độc lập (ví dụ provider Google/Veo và Kling chỉ khi API hiện hành được xác minh).
2. Capability-based UI: chỉ hiện aspect ratio, duration, resolution, reference mode mà model hỗ trợ thực tế.
3. Multiple takes per scene, giới hạn mặc định thấp (ví dụ tối đa 2 hoặc 3 take) và cần user xác nhận chi phí.
4. Track provider task ID, polling, errors, retry an toàn, download result.
5. Compare takes, preview, favorite, reject, select final take.
6. Nếu provider không hỗ trợ camera/character controls, không hiển thị control giả.
7. Google Flow manual handoff: export scene brief, prompt, reference images; có hướng dẫn mở Flow; import video và metadata đã tải về. Không browser automation hoặc endpoint không chính thức.
8. Có quota/budget preflight trước mỗi generation.

Acceptance:
- Ít nhất một provider video API được cấu hình và tạo clip thật.
- Multiple takes được quản lý theo scene.
- Import clip từ Flow gắn đúng scene.
- Không retry job tốn phí khi trạng thái request trước chưa rõ.
```

## M7 — Audio, Subtitle và Rendering

```text
Triển khai M7 — Audio Production & Final Rendering.

Yêu cầu:
1. TTS adapter và voice list được xác minh, ưu tiên tiếng Việt.
2. Transcript editor trước khi TTS; preview voice; regenerate từng đoạn.
3. Hỗ trợ nhiều voice/speaker nếu provider thực tế cho phép.
4. Tạo/import music và SFX có quyền sử dụng; không tải nhạc có bản quyền trái phép.
5. FFmpeg render timeline: scene order, trim, transition, voiceover, music, SFX, audio ducking, fade, subtitle SRT/ASS.
6. Presets 9:16, 16:9; 1080p/4K chỉ khi phù hợp source/capability. Ghi rõ upscale.
7. Preview timeline và estimated output size/duration.
8. Lưu RenderJob, logs, output metadata và project assets.

Acceptance:
- Xuất MP4 có video, voice, subtitle và audio mix.
- Audio/video sync được kiểm tra.
- Lỗi FFmpeg có log dễ đọc và retry không mất assets gốc.
```

## M8 — AI Film Studio

```text
Triển khai M8 — AI Film & Story Studio.

Yêu cầu:
1. Story Bible: premise, theme, world, plot, acts, ending.
2. Character Bible: appearance, costume, personality, voice, reference images.
3. Location Bible và Visual Bible.
4. Screenplay nhiều cảnh, dialogue, action, scene transitions.
5. Storyboard liên kết character/location/style references.
6. Video takes theo scene, maintain reference chain và user approval.
7. Voice profiles, ambience, dialogue, SFX/music.
8. Timeline render phim ngắn; hỗ trợ nhiều aspect ratio.
9. Theo dõi continuity warnings (trang phục, nhân vật, thời gian, bối cảnh).

Acceptance:
- Tạo được project phim nhiều cảnh; character/location assets được tái sử dụng.
- Người dùng duyệt từng giai đoạn.
- Render/export và reopen project được.
```

## M9 — Quality, Backup và Windows Packaging

```text
Triển khai M9 — Reliability & Windows Packaging.

Yêu cầu:
1. Backup/restore database và media; verify backup integrity.
2. Settings: storage path, temp cleanup, provider credentials reference, render defaults, timezone.
3. Logs/diagnostics và redact secrets.
4. Windows start/stop scripts; xử lý port conflict; health checks.
5. Đánh giá Tauri packaging hoặc desktop wrapper phù hợp, chỉ thực hiện sau khi local web app ổn định.
6. Regression tests toàn luồng.
7. README cài đặt trên Windows sạch, không phụ thuộc IDE.
8. Không tự động chạy app startup với quyền admin nếu không cần.

Acceptance:
- Cài và chạy theo README trên Windows.
- Backup và restore thành công.
- Test suite chính pass.
- Không lộ API keys/log secrets.
```

---

## Prompt kiểm tra sau mỗi Milestone

```text
Hãy thực hiện một đợt code review và acceptance review cho milestone vừa triển khai.

1. Đọc requirements/tasks và so sánh từng acceptance criterion.
2. Chạy backend tests, frontend typecheck/build và integration tests.
3. Kiểm tra database migrations và dữ liệu có persist sau restart.
4. Kiểm tra không có mock data bị hiển thị như dữ liệu thật.
5. Kiểm tra API key không xuất hiện trong frontend bundle/log/Git.
6. Chụp UI screenshot và đối chiếu Stitch reference.
7. Liệt kê bug, rủi ro, chức năng pending và provider chưa cấu hình.
8. Sửa lỗi thuộc milestone hiện tại trước khi kết luận.
9. Chỉ đánh dấu task complete khi đã có bằng chứng kiểm thử.
10. Không triển khai milestone tiếp theo trong lượt review này.
```
