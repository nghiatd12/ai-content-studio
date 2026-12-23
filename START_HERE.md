# AI Content Studio — Kiro Handoff

1. Giải nén archive này vào workspace hoặc copy `docs/` và `design/` vào repo.
2. Mở repo bằng Kiro hoặc Antigravity.
3. Gửi nội dung `docs/MASTER_PROMPT_KIRO_ANTIGRAVITY.md` cho agent.
4. Yêu cầu agent bắt đầu M0 và M1, không code dàn trải.
5. Dùng `docs/MILESTONE_PROMPTS.md` để tiếp tục M2–M9 sau khi nghiệm thu milestone trước.

Tài liệu chi tiết nằm trong `docs/AIContentStudio_Implementation_Plan.md`.
Ảnh Stitch chuẩn nằm trong `design/references/screens/`; HTML prototype nằm trong `design/prototypes/`; design system nằm trong `design/ai_content_studio_design_system.md`.

Lưu ý: prototype HTML của Stitch là tài liệu tham khảo, không phải code React production. Các model/provider trong hình là placeholder; agent phải xác minh API, model, region, quota và pricing tại thời điểm triển khai.
