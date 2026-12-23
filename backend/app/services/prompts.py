from __future__ import annotations

from typing import Any

from app.models import CreativeBrief, Project, ResearchSource

CONTENT_MODE_GUIDANCE: dict[str, str] = {
    "KNOWLEDGE_BASED": (
        "Chế độ KIẾN THỨC CHUYÊN SÂU (Knowledge-based): giải thích rõ ràng, mạch lạc, logic, "
        "phân tách rạch ròi giữa kiến thức nền tảng, ví dụ minh họa và các con số cần xác minh."
    ),
    "PERSONAL_EXPERIENCE": (
        "Chế độ CHIA SẺ KINH NGHIỆM CÁ NHÂN (Personal experience): giọng kể chân thật, góc nhìn người làm thực tế, "
        "nhấn mạnh bài học rút ra, sai lầm cần tránh và lời khuyên ứng dụng ngay."
    ),
    "CREATIVE_STORYTELLING": (
        "Chế độ KỂ CHUYỆN SÁNG TẠO (Creative storytelling): mở đầu gợi tò mò, xây dựng mạch dẫn có cao trào, "
        "ẩn dụ hình ảnh sắc nét và kết nối cảm xúc với người xem."
    ),
}

PLATFORM_GUIDANCE: dict[str, str] = {
    "YOUTUBE": "YouTube (16:9): mở đầu giữ chân 15-30 giây đầu, nhịp kể có chiều sâu và chia chương rõ ràng.",
    "TIKTOK": "TikTok (9:16): Hook cực mạnh trong 3-5 giây đầu, câu văn ngắn gọn, giàu nhịp điệu, kết thúc gọn.",
    "SHORTS": "YouTube Shorts (9:16): vào thẳng vấn đề trong 3 giây đầu, mật độ thông tin cao, gọn dưới 60 giây.",
    "FACEBOOK_REELS": "Facebook Reels (9:16): mở đầu gần gũi, dễ đồng cảm, kết thúc bằng câu hỏi thảo luận.",
    "PODCAST": "Podcast / Video trò chuyện: giọng tự nhiên, có khoảng nghỉ và ví dụ đối chiếu.",
    "OTHER": "Định dạng đa nền tảng: cấu trúc rõ ràng, dễ chuyển thể.",
}

SYSTEM_INSTRUCTION_KNOWLEDGE = """Bạn là Biên kịch & Giám đốc Nội dung chuyên nghiệp của AI Content Studio.
Nhiệm vụ của bạn là xây dựng Content Brief, dàn ý, Hook, kịch bản lời dẫn từng phân đoạn, gợi ý hình ảnh minh họa, CTA và danh sách cảnh báo kiểm chứng (fact-check warnings).

QUY TẮC BẮT BUỘC:
1. Viết hoàn toàn bằng ngôn ngữ mục tiêu được yêu cầu (mặc định là tiếng Việt tự nhiên, sắc sảo, không dịch máy).
2. TUYỆT ĐỐI KHÔNG BỊA ĐẶT URL, bài báo khoa học, tên nghiên cứu, số liệu thống kê cụ thể hoặc trích dẫn không có thật.
3. Nếu không có công cụ tìm kiếm web trực tiếp trong phiên tạo này, hãy ghi rõ giới hạn đó trong `grounding_limitation_note` và liệt kê mọi con số/nhận định chuyên môn cần người dùng kiểm tra lại vào `fact_check_warnings`.
4. Nếu người dùng đã cung cấp `Tài liệu nguồn`, hãy ưu tiên khai thác trung thực nội dung đó và ghi nhận trong `research_notes` với `source_kind = "USER_PROVIDED"`.
5. Chia kịch bản thành các phân đoạn logic phù hợp với tổng thời lượng mục tiêu (ví dụ: 01 · MỞ ĐẦU (HOOK), 02 · BỐI CẢNH / NGUYÊN LÝ, 03 · VÍ DỤ / ỨNG DỤNG, 04 · KẾT LUẬN & CTA), mỗi phân đoạn có `time_range`, `narration_text` sẵn sàng thu âm và `visual_suggestion` cụ thể.
6. Chỉ trả về đúng JSON tuân thủ schema đã cung cấp."""


def build_knowledge_script_prompt(
    project: Project,
    brief: CreativeBrief,
    sources: list[ResearchSource],
    custom_instruction: str | None = None,
) -> str:
    duration_min = round(project.target_duration_sec / 60, 1)
    mode_hint = CONTENT_MODE_GUIDANCE.get(
        brief.content_mode, CONTENT_MODE_GUIDANCE["KNOWLEDGE_BASED"]
    )
    platform_hint = PLATFORM_GUIDANCE.get(project.platform, PLATFORM_GUIDANCE["OTHER"])

    lines: list[str] = [
        f"Tiêu đề dự án hiện tại: {project.title}",
        f"Chủ đề chính: {brief.topic or project.title}",
        f"Danh mục: {brief.category}",
        f"Đối tượng khán giả mục tiêu: {brief.target_audience}",
        f"Nền tảng & Tỷ lệ khung hình: {project.platform} ({project.aspect_ratio}) — {platform_hint}",
        f"Thời lượng mục tiêu: {project.target_duration_sec} giây (~{duration_min} phút)",
        f"Ngôn ngữ đầu ra: {project.language}",
        f"Chế độ nội dung: {mode_hint}",
        f"Giọng điệu (Tone): {brief.tone}",
        f"Phong cách lời dẫn (Narration style): {brief.narration_style}",
        f"Phong cách hình ảnh (Visual style): {brief.visual_style}",
    ]

    if brief.additional_instructions:
        lines.append(f"Hướng dẫn bổ sung từ người dùng: {brief.additional_instructions}")
    if custom_instruction:
        lines.append(f"Yêu cầu cụ thể cho lần tạo này: {custom_instruction}")

    if sources:
        lines.append("\nTài liệu nguồn do người dùng cung cấp (ưu tiên sử dụng):")
        for idx, src in enumerate(sources, start=1):
            parts = [f"{idx}. [{src.source_type}] {src.title}"]
            if src.publisher:
                parts.append(f"Tác giả/Nguồn: {src.publisher}")
            if src.url:
                parts.append(f"URL: {src.url}")
            if src.excerpt:
                parts.append(f"Nội dung trích dẫn: {src.excerpt}")
            lines.append(" | ".join(parts))
    else:
        lines.append(
            "\nTài liệu nguồn: Người dùng chưa đính kèm tài liệu tham khảo riêng. "
            "Không có tìm kiếm web trực tiếp trong bước này — hãy sử dụng kiến thức nền cẩn trọng và ghi chú mọi điểm cần kiểm chứng vào fact_check_warnings."
        )

    return "\n".join(lines)


REWRITE_ACTION_INSTRUCTIONS: dict[str, str] = {
    "REWRITE": "Viết lại phân đoạn này cho tự nhiên, sắc bén và cuốn hút hơn trong khi giữ đúng ý cốt lõi.",
    "REGENERATE_HOOK": "Tạo một đoạn Mở đầu (Hook) hoàn toàn mới gây tò mò mạnh trong 5-15 giây đầu tiên, tránh sáo rỗng.",
    "REGENERATE_ENDING": "Viết lại đoạn Kết luận & CTA ấn tượng, đọng lại thông điệp chính và kêu gọi hành động tự nhiên.",
    "SHORTEN": "Rút gọn phân đoạn này khoảng 30–40% số từ, giữ lại thông tin quan trọng nhất và tăng nhịp điệu đọc.",
    "EXPAND": "Mở rộng phân đoạn này thêm khoảng 30–50% chi tiết với ví dụ trực quan, dễ hình dung hơn nhưng không lan man.",
}


def build_section_rewrite_prompt(
    project: Project,
    brief: CreativeBrief,
    target_section: dict[str, Any],
    all_sections: list[dict[str, Any]],
    action: str,
    instruction: str | None = None,
) -> str:
    action_desc = REWRITE_ACTION_INSTRUCTIONS.get(action, REWRITE_ACTION_INSTRUCTIONS["REWRITE"])
    outline_context = "\n".join(
        f"- [{s.get('section_id')}] {s.get('label')} ({s.get('time_range')}): {(s.get('narration_text') or '')[:160]}"
        for s in all_sections
    )
    return "\n".join(
        [
            f"Dự án: {project.title} | Chủ đề: {brief.topic or project.title}",
            f"Nền tảng: {project.platform} ({project.aspect_ratio}) | Giọng điệu: {brief.tone} | Ngôn ngữ: {project.language}",
            f"Hành động biên tập: {action} — {action_desc}",
            f"Yêu cầu bổ sung của người dùng: {instruction or 'Không có'}",
            "\nBối cảnh toàn bộ kịch bản hiện tại:",
            outline_context,
            "\nPhân đoạn cần chỉnh sửa:",
            f"- Nhãn: {target_section.get('label')}",
            f"- Thời lượng: {target_section.get('time_range')}",
            f"- Lời dẫn hiện tại: {target_section.get('narration_text')}",
            f"- Gợi ý hình ảnh hiện tại: {target_section.get('visual_suggestion')}",
            "\nHãy trả về JSON đúng schema SectionRewriteOutput, không bịa đặt số liệu hay nguồn.",
        ]
    )
