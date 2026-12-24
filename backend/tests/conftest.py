from __future__ import annotations

# --- Test isolation (must run before any `app` import) -----------------------
# app.db.session builds its engine at import time from DATABASE_URL, and the
# FastAPI lifespan opens SessionLocal. Force a throwaway DB + storage for the
# whole test session so pytest can never touch data/ai_content_studio.db or the
# real storage/ tree, and blank API keys so no live provider can be reached.
import atexit as _atexit
import os as _os
import shutil as _shutil
import tempfile as _tempfile
from pathlib import Path as _Path

_REPO_ROOT = _Path(__file__).resolve().parents[2]
_PROTECTED_DIRS = [(_REPO_ROOT / "data").resolve(), (_REPO_ROOT / "storage").resolve()]
_SESSION_TMP = _Path(_tempfile.mkdtemp(prefix="acs_pytest_session_"))
_os.environ["DATABASE_URL"] = f"sqlite:///{(_SESSION_TMP / 'session.db').as_posix()}"
_os.environ["STORAGE_ROOT"] = str(_SESSION_TMP / "storage")
_os.environ["AUDIO_MODE"] = "FREE_ONLY"
_os.environ["ALLOW_PAID_PROVIDERS"] = "false"
_os.environ["ALLOW_PAID_API_CALLS"] = "false"
_os.environ["ENABLE_AUTO_BILLING"] = "false"
if _os.environ.get("RUN_LIVE_GEMINI_SMOKE") != "1":
    _os.environ["GEMINI_BILLING_TIER"] = "UNKNOWN"
    for _key in (
        "GEMINI_API_KEY",
        "ELEVENLABS_API_KEY",
        "MUREKA_API_KEY",
        "KLING_ACCESS_KEY",
        "KLING_SECRET_KEY",
        "GOOGLE_CLOUD_TTS_CREDENTIALS",
    ):
        _os.environ[_key] = ""
_atexit.register(_shutil.rmtree, _SESSION_TMP, True)


def _is_protected(path: _Path) -> bool:
    resolved = path.resolve()
    return any(resolved == d or resolved.is_relative_to(d) for d in _PROTECTED_DIRS)


def _assert_test_isolation() -> None:
    import pytest as _pytest

    from app.core.config import get_settings
    from app.db.session import engine as _engine

    settings = get_settings()
    db_path = _engine.url.database
    problems = []
    if not db_path or db_path == ":memory:":
        problems.append(f"unexpected engine database: {db_path!r}")
    elif _is_protected(_Path(db_path)):
        problems.append(f"engine points at real local data: {db_path}")
    if _is_protected(settings.resolved_storage_root):
        problems.append(f"storage root points at real storage: {settings.resolved_storage_root}")
    if problems:
        _pytest.exit("REFUSING TO RUN TESTS: " + "; ".join(problems), returncode=2)


_assert_test_isolation()
# -----------------------------------------------------------------------------

from collections.abc import Generator
from pathlib import Path
from typing import TypeVar

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import (
    get_audio_provider_dep,
    get_image_provider_dep,
    get_text_provider_dep,
    get_video_analysis_provider_dep,
    get_video_provider_dep,
)
from app.db.base import Base
from app.db.session import create_db_engine, get_db
from app.main import create_app
from app.providers.base import (
    AudioGenerationProvider,
    AudioSynthesisResult,
    ConnectionTestResult,
    GeneratedImageItem,
    GeneratedVideoClip,
    ImageGenerationProvider,
    ImageGenerationResult,
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
    StructuredGenerationResult,
    TextGenerationProvider,
    TTSVoiceOption,
    VideoAnalysisProvider,
    VideoCapabilitySpec,
    VideoGenerationProvider,
    VideoGenerationResult,
)
from app.providers.registry import ensure_default_providers
from app.schemas.knowledge_apply import (
    AppliedNarrationSection,
    StoryboardProposalScene,
    StructuredKnowledgeAppliedOutput,
    TechniqueApplicationItem,
)
from app.schemas.reference import (
    AnalyzedInsightItem,
    AnalyzedStyleDNA,
    AnalyzedTimelineSegment,
    AnalyzedTranscriptSegment,
    StructuredVideoAnalysisOutput,
)
from app.schemas.script import (
    FactCheckWarningItem,
    ReferencedSourceNote,
    SectionRewriteOutput,
    StructuredContentBrief,
    StructuredKnowledgeScriptOutput,
    StructuredNarrationSection,
)
from app.schemas.production import (
    FilmActItem,
    GeneratedFilmCharacter,
    GeneratedFilmLocation,
    GeneratedFilmScreenplayScene,
    StructuredFilmScreenplayOutput,
)
from app.schemas.storyboard import (
    GeneratedBibleItem,
    GeneratedSceneItem,
    StructuredStoryboardOutput,
)

TModel = TypeVar("TModel", bound=BaseModel)


class MockTextProviderForTests(TextGenerationProvider):
    """TEST-ONLY mock provider. Never used in production runtime."""

    def __init__(self, fail_with: ProviderError | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[dict[str, object]] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_text",
            display_name="Mock Gemini (Test Only)",
            capability="TEXT",
            supports_structured_output=True,
        )

    def is_configured(self) -> bool:
        return self.fail_with is None or self.fail_with.code != "PROVIDER_NOT_CONFIGURED"

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        temperature: float = 0.7,
    ) -> StructuredGenerationResult[TModel]:
        self.calls.append(
            {
                "schema": response_schema.__name__,
                "model": model or "gemini-test-mock",
                "prompt": prompt,
            }
        )
        if self.fail_with is not None:
            raise self.fail_with

        if response_schema is StructuredKnowledgeScriptOutput:
            payload = StructuredKnowledgeScriptOutput(
                suggested_title="Hiểu Đúng Về Chip Lượng Tử Trong 5 Phút",
                content_brief=StructuredContentBrief(
                    summary="Giải thích cơ chế qubit và chồng chập lượng tử bằng ví dụ đồng xu.",
                    main_message="Chip lượng tử giải quyết song song bài toán tổ hợp nhưng không thay thế laptop hằng ngày.",
                    target_audience_fit="Trình bày bằng ẩn dụ trực quan cho người yêu công nghệ.",
                    hook="Vì sao một con chip nhỏ bằng đầu ngón tay lại giải bài toán hàng nghìn năm chỉ trong vài phút?",
                    outline=[
                        "Mở đầu bằng câu hỏi gây tò mò về siêu máy tính",
                        "So sánh Bit cổ điển và Qubit lượng tử",
                        "Ứng dụng thực tế trong dược phẩm và vật liệu",
                        "Kết luận thực tế và CTA theo dõi kênh",
                    ],
                    cta="Hãy bình luận chủ đề công nghệ tiếp theo bạn muốn giải mã.",
                    key_takeaways=[
                        "Qubit khai thác trạng thái chồng chập",
                        "Cần môi trường làm lạnh cực sâu để giảm nhiễu",
                        "Phù hợp mô phỏng phân tử và tối ưu hóa",
                    ],
                ),
                narration_sections=[
                    StructuredNarrationSection(
                        section_id="sec-01",
                        label="MỞ ĐẦU (HOOK)",
                        section_type="HOOK",
                        time_range="00:00 – 00:35",
                        narration_text="Vì sao một con chip nhỏ bằng đầu ngón tay lại có thể giải bài toán mà siêu máy tính cần hàng nghìn năm?",
                        visual_suggestion="Cận cảnh chip lượng tử trong buồng làm lạnh cryogenic.",
                    ),
                    StructuredNarrationSection(
                        section_id="sec-02",
                        label="NGUYÊN LÝ CỐT LÕI",
                        section_type="CORE",
                        time_range="00:35 – 02:30",
                        narration_text="Bit truyền thống chỉ mang giá trị 0 hoặc 1, còn qubit tồn tại ở trạng thái chồng chập như đồng xu đang xoay.",
                        visual_suggestion="Đồ họa 3D so sánh đồng xu đứng yên và đồng xu đang xoay.",
                    ),
                    StructuredNarrationSection(
                        section_id="sec-03",
                        label="KẾT LUẬN & CTA",
                        section_type="CTA",
                        time_range="02:30 – 03:20",
                        narration_text="Chip lượng tử không thay thế laptop của bạn ngay lập tức, nhưng sẽ định hình tương lai khoa học vật liệu. Hãy đăng ký kênh để xem tập tiếp theo.",
                        visual_suggestion="Toàn cảnh phòng thí nghiệm và khung hình đăng ký cuối video.",
                    ),
                ],
                research_notes=[
                    ReferencedSourceNote(
                        title="Kiến thức tổng quan về điện toán lượng tử",
                        source_kind="MODEL_GENERAL_KNOWLEDGE",
                        note="Tổng hợp nguyên lý nền tảng, không viện dẫn URL bên ngoài.",
                    )
                ],
                fact_check_warnings=[
                    FactCheckWarningItem(
                        claim="So sánh thời gian giải bài toán hàng nghìn năm giữa siêu máy tính và chip lượng tử",
                        reason="Chỉ đúng với một số bài toán benchmark chuyên biệt, cần đối chiếu công bố gốc.",
                        verification_status="NEEDS_VERIFICATION",
                        suggested_check="Đối chiếu tài liệu công bố benchmark mới nhất từ IBM hoặc Google Quantum AI.",
                    )
                ],
                grounding_limitation_note="Phiên tạo này không bật tìm kiếm web trực tiếp; mọi số liệu chuyên môn cần người dùng tự xác minh trước khi xuất bản.",
            )
            return StructuredGenerationResult(
                data=payload,  # type: ignore[arg-type]
                model=model or "gemini-test-mock",
                provider="gemini_text",
                usage=ProviderUsage(input_tokens=420, output_tokens=680, total_tokens=1100),
                raw_text=payload.model_dump_json(),
            )

        if response_schema is SectionRewriteOutput:
            rewritten = SectionRewriteOutput(
                label="MỞ ĐẦU (HOOK) — BẢN MỚI",
                time_range="00:00 – 00:30",
                narration_text="Điều gì xảy ra khi một phép tính mất cả nghìn năm được thu gọn xuống còn vài phút?",
                visual_suggestion="Cắt nhanh từ đồng hồ cát sang vi mạch lượng tử phát sáng xanh cyan.",
                change_note="Tăng nhịp mở đầu và rút gọn câu hỏi dẫn.",
            )
            return StructuredGenerationResult(
                data=rewritten,  # type: ignore[arg-type]
                model=model or "gemini-test-mock",
                provider="gemini_text",
                usage=ProviderUsage(input_tokens=180, output_tokens=120, total_tokens=300),
                raw_text=rewritten.model_dump_json(),
            )

        if response_schema is StructuredKnowledgeAppliedOutput:
            applied = StructuredKnowledgeAppliedOutput(
                suggested_title="Giải Mã Pin Thể Rắn: Bước Nhảy Vọt Của Xe Điện Tương Lai",
                content_brief=StructuredContentBrief(
                    summary="Video phân tích công nghệ pin thể rắn bằng cấu trúc kể chuyện trực quan kết hợp mở đầu tương phản.",
                    main_message="Pin thể rắn thay dung dịch điện phân lỏng bằng vật liệu rắn giúp tăng mật độ năng lượng và an toàn hơn.",
                    target_audience_fit="Người xem quan tâm công nghệ xe điện và năng lượng sạch.",
                    hook="Điều gì khiến một viên pin có thể sạc đầy trong 10 phút mà vẫn hạn chế nguy cơ cháy nổ?",
                    outline=[
                        "Mở đầu bằng câu hỏi tương phản về thời gian sạc pin xe điện",
                        "Cơ chế khác biệt giữa pin Lithium-ion truyền thống và pin thể rắn",
                        "Thách thức sản xuất hàng loạt và lộ trình thương mại hóa",
                        "Kết luận thực tế và CTA thảo luận",
                    ],
                    cta="Bạn nghĩ yếu tố nào quan trọng hơn khi chọn xe điện: tầm chạy hay tốc độ sạc? Hãy bình luận bên dưới.",
                    key_takeaways=[
                        "Chất điện phân rắn thay thế chất điện phân lỏng dễ cháy",
                        "Mật độ năng lượng lý thuyết cao hơn giúp xe nhẹ hơn",
                        "Chi phí sản xuất và độ bền chu kỳ sạc vẫn đang được tối ưu",
                    ],
                ),
                narration_sections=[
                    AppliedNarrationSection(
                        section_id="sec-01",
                        label="MỞ ĐẦU (HOOK)",
                        section_type="HOOK",
                        time_range="00:00 – 00:30",
                        narration_text="Điều gì khiến một khối pin mới có thể nạp năng lượng chỉ trong 10 phút nhưng vẫn an toàn hơn trước va đập nhiệt?",
                        visual_suggestion="Cắt thẳng vào cận cảnh mô hình cấu trúc tinh thể pin phát sáng cyan trên nền tối, không fade-in đen.",
                        applied_technique_notes=[
                            "Áp dụng 'Mở đầu trực diện không fade-in' để vào thẳng khung hình điểm nhấn ngay giây 00:00."
                        ],
                    ),
                    AppliedNarrationSection(
                        section_id="sec-02",
                        label="NGUYÊN LÝ & THÁCH THỨC",
                        section_type="CORE",
                        time_range="00:30 – 02:45",
                        narration_text="Trong pin truyền thống, ion di chuyển qua dung dịch điện phân lỏng. Pin thể rắn thay lớp dung dịch đó bằng vật liệu gốm hoặc polymer rắn ổn định hơn.",
                        visual_suggestion="So sánh đồ họa 2 lớp giữa pin lỏng và pin thể rắn với nhịp cắt dứt khoát theo từng ý.",
                        applied_technique_notes=[
                            "Áp dụng 'Cắt cứng chuyển tông màu' khi chuyển từ pin truyền thống sang công nghệ pin thể rắn."
                        ],
                    ),
                    AppliedNarrationSection(
                        section_id="sec-03",
                        label="KẾT LUẬN & CTA",
                        section_type="CTA",
                        time_range="02:45 – 03:30",
                        narration_text="Pin thể rắn chưa thay thế ngay toàn bộ thị trường trong năm nay, nhưng đang mở ra cuộc đua mới về vật liệu. Bạn kỳ vọng điều gì nhất ở thế hệ xe điện tới?",
                        visual_suggestion="Toàn cảnh tuyến đường cao tốc lúc hoàng hôn và câu hỏi mở trên màn hình.",
                        applied_technique_notes=[
                            "Giữ nhịp kết gọn, mở câu hỏi thảo luận tự nhiên cho khán giả."
                        ],
                    ),
                ],
                storyboard_proposals=[
                    StoryboardProposalScene(
                        scene_no=1,
                        title="Cận cảnh lõi tinh thể pin thể rắn",
                        section_id="sec-01",
                        duration_sec=8,
                        shot_type="Cận cảnh Macro",
                        camera_movement="Push-in chậm 5%",
                        lighting_color="Low-key nền tối, ánh sáng viền xanh cyan nổi bật",
                        editing_note="Mở khung hình trực diện tại 00:00, không fade-in",
                        applied_techniques=["Mở đầu trực diện không fade-in"],
                        visual_prompt_idea="Macro studio shot of futuristic solid-state battery crystal core on dark obsidian surface, cyan rim light, crisp contrast",
                    ),
                    StoryboardProposalScene(
                        scene_no=2,
                        title="Đối chiếu cắt lớp pin lỏng và pin rắn",
                        section_id="sec-02",
                        duration_sec=14,
                        shot_type="Trung cảnh đồ họa 3D",
                        camera_movement="Slider ngang mượt từ trái sang phải",
                        lighting_color="Ánh sáng phòng lab sạch, phân tách 2 tông màu ấm và lạnh",
                        editing_note="Hard cut đổi tông màu khi chuyển sang pin thể rắn",
                        applied_techniques=["Cắt cứng chuyển tông màu"],
                        visual_prompt_idea="Clean technical 3D cross-section comparing liquid electrolyte cell vs solid ceramic electrolyte battery, minimalist dark studio",
                    ),
                ],
                technique_applications=[
                    TechniqueApplicationItem(
                        technique_name="Mở đầu trực diện không fade-in",
                        source_knowledge_name="Phong cách Tài liệu Kiểm thử",
                        where_applied="Phân đoạn sec-01 (00:00 – 00:30) & Cảnh 1",
                        how_applied="Đưa thẳng khung hình macro tinh thể pin tương phản cao ngay giây đầu tiên kèm câu hỏi tò mò thay vì màn hình mở đầu chậm.",
                    )
                ],
                originality_statement="Toàn bộ kịch bản, ví dụ về pin thể rắn và đề xuất cảnh quay được viết mới 100%, chỉ học hỏi nguyên lý mở đầu trực diện và cách cắt chuyển tông màu từ kho kiến thức.",
                fact_check_warnings=[
                    FactCheckWarningItem(
                        claim="Mốc sạc đầy trong 10 phút cho pin thể rắn",
                        reason="Thông số thử nghiệm khác nhau tùy hãng sản xuất và điều kiện phòng thí nghiệm.",
                        verification_status="NEEDS_VERIFICATION",
                        suggested_check="Đối chiếu công bố kỹ thuật mới nhất của nhà sản xuất pin trước khi thu âm.",
                    )
                ],
                grounding_limitation_note="Phiên tạo này không bật tìm kiếm web trực tiếp; cần kiểm chứng các con số kỹ thuật trước khi xuất bản.",
            )
            return StructuredGenerationResult(
                data=applied,  # type: ignore[arg-type]
                model=model or "gemini-test-mock",
                provider="gemini_text",
                usage=ProviderUsage(input_tokens=640, output_tokens=890, total_tokens=1530),
                raw_text=applied.model_dump_json(),
            )

        if response_schema is StructuredStoryboardOutput:
            sb_out = StructuredStoryboardOutput(
                change_summary="Phân rã kịch bản thành 3 phân cảnh tiêu chuẩn.",
                scenes=[
                    GeneratedSceneItem(
                        title="Mở đầu cận cảnh vi mạch lượng tử",
                        duration_sec=8,
                        narration_text="Vì sao một con chip nhỏ bằng đầu ngón tay lại giải bài toán hàng nghìn năm chỉ trong vài phút?",
                        visual_description="Cận cảnh chip lượng tử đặt trong buồng cryogenic ánh sáng xanh cyan trên nền tối.",
                        shot_type="Cận cảnh Macro",
                        camera_angle="Góc thấp nhẹ",
                        camera_movement="Push-in chậm",
                        subject_movement="Ánh sáng chạy dọc các đường dẫn siêu dẫn",
                        lighting="Low-key nền tối, ánh sáng viền cyan và tím nhẹ",
                        composition="Chủ thể đặt giữa khung hình, hậu cảnh xóa phông sâu",
                        mood="Huyền bí, công nghệ cao",
                        image_prompt="Macro cinematic shot of a quantum processor chip inside a dark cryogenic chamber, glowing cyan rim lighting, deep obsidian background, ultra sharp 16:9",
                        video_prompt="Slow dolly push-in towards glowing quantum chip in dark cryogenic chamber, subtle cyan light pulses",
                    ),
                    GeneratedSceneItem(
                        title="Minh họa Bit cổ điển và Qubit",
                        duration_sec=12,
                        narration_text="Bit truyền thống chỉ mang giá trị 0 hoặc 1, còn qubit tồn tại ở trạng thái chồng chập như đồng xu đang xoay.",
                        visual_description="Bố cục chia đôi màn hình: bên trái đồng xu đứng yên, bên phải đồng xu đang xoay phát sáng.",
                        shot_type="Trung cảnh đồ họa 3D",
                        camera_angle="Ngang tầm mắt",
                        camera_movement="Pan ngang mượt",
                        subject_movement="Đồng xu lượng tử xoay tròn tạo vệt sáng mảnh",
                        lighting="Ánh sáng phòng studio sạch, tương phản trung bình",
                        composition="Bố cục đối xứng hai nửa khung hình",
                        mood="Rõ ràng, khoa học",
                        image_prompt="Clean minimalist 3D split-screen diagram comparing a static metallic coin on the left and a spinning glowing cyan coin on the right, dark slate studio",
                        video_prompt="Smooth horizontal camera pan across spinning luminous coin with subtle motion blur",
                    ),
                    GeneratedSceneItem(
                        title="Phòng thí nghiệm và lời kết CTA",
                        duration_sec=10,
                        narration_text="Chip lượng tử không thay thế laptop của bạn ngay lập tức, nhưng sẽ định hình tương lai khoa học vật liệu.",
                        visual_description="Toàn cảnh phòng thí nghiệm hiện đại, chuyên gia quan sát bảng dữ liệu trên màn hình lớn.",
                        shot_type="Toàn cảnh",
                        camera_angle="Ngang tầm mắt",
                        camera_movement="Dolly lùi chậm",
                        subject_movement="Nhà nghiên cứu bước qua màn hình hiển thị mô phỏng phân tử",
                        lighting="Ánh sáng mát hiện đại, điểm nhấn xanh lam",
                        composition="Quy tắc 1/3, chừa khoảng trống bên phải cho đồ họa CTA",
                        mood="Truyền cảm hứng, thực tế",
                        image_prompt="Wide cinematic shot of a modern quantum research laboratory, scientist reviewing molecular simulation on dark glass display, cool slate and violet accents",
                        video_prompt="Slow dolly out revealing full modern science laboratory with soft ambient light",
                    ),
                ],
                suggested_bibles=[
                    GeneratedBibleItem(
                        bible_type="VISUAL",
                        name="Bảng màu Obsidian Tech",
                        description="Tông nền tối slate/obsidian kết hợp ánh sáng viền cyan và nhấn violet.",
                        prompt_keywords="dark obsidian studio, cyan rim light, clean high contrast, cinematic lighting",
                        color_palette="#101216, #1B2028, #55B8C8, #8B7CFF",
                        lighting_notes="Low-key rim lighting, tránh nền trắng chói",
                    ),
                    GeneratedBibleItem(
                        bible_type="LOCATION",
                        name="Phòng thí nghiệm Cryogenic",
                        description="Không gian phòng lab tối giản, kính phản chiếu sạch và buồng làm lạnh mạ đồng-vàng.",
                        prompt_keywords="modern cryogenic quantum lab, dark glass panels, brushed metal",
                        color_palette="dark slate, copper accents, cyan light",
                        lighting_notes="Chiếu sáng định hướng từ trên xuống",
                    ),
                ],
            )
            return StructuredGenerationResult(
                data=sb_out,  # type: ignore[arg-type]
                model=model or "gemini-test-mock",
                provider="gemini_text",
                usage=ProviderUsage(input_tokens=510, output_tokens=740, total_tokens=1250),
                raw_text=sb_out.model_dump_json(),
            )

        if response_schema is StructuredFilmScreenplayOutput:
            film_out = StructuredFilmScreenplayOutput(
                logline="Trên trạm quỹ đạo mưa neon, kỹ sư Lyra phát hiện tín hiệu lạ từ hành tinh Kepler-186f.",
                premise="Một tín hiệu lượng tử đánh thức bí mật bị lãng quên về nguồn gốc trạm quỹ đạo.",
                theme="Niềm tin và sự kết nối giữa con người với công nghệ trong cô độc.",
                world_setting="Trạm quỹ đạo Obsidian năm 2140, ánh đèn neon xanh cyan phản chiếu qua kính mưa bụi.",
                plot_summary="Lyra giải mã tín hiệu lạ cùng chỉ huy Kael và đối mặt quyết định mở cổng liên lạc.",
                acts=[
                    FilmActItem(act_no=1, title="Hồi I — Tín hiệu lúc nửa đêm", summary="Lyra phát hiện xung lượng tử bất thường."),
                    FilmActItem(act_no=2, title="Hồi II — Đối thoại khoang điều khiển", summary="Kael cảnh báo rủi ro nhưng Lyra tìm ra mẫu toán học."),
                    FilmActItem(act_no=3, title="Hồi III — Mở khóa quỹ đạo", summary="Ánh sáng mới mở ra hành trình tới Kepler-186f."),
                ],
                ending_notes="Khung hình kéo rộng toàn trạm quỹ đạo phát sáng rực rỡ giữa khoảng không.",
                characters=[
                    GeneratedFilmCharacter(
                        name="Lyra Vance",
                        role="Kỹ sư tín hiệu chính",
                        appearance="Nữ kỹ sư tóc ngắn đen, ánh mắt sắc sảo",
                        costume="Áo khoác phi hành gia màu xám đen viền phát quang xanh cyan",
                        personality="Kiên định, tò mò, tinh tế",
                        voice_profile="Aoede",
                    ),
                    GeneratedFilmCharacter(
                        name="Chỉ huy Kael",
                        role="Trưởng trạm quỹ đạo",
                        appearance="Nam trung niên râu cắt gọn, điềm tĩnh",
                        costume="Đồng phục chỉ huy xanh đậm",
                        personality="Thận trọng, giàu trách nhiệm",
                        voice_profile="Charon",
                    ),
                ],
                locations=[
                    GeneratedFilmLocation(
                        name="Khoang quan sát Quỹ đạo",
                        description="Phòng điều khiển tối giản với vòm kính nhìn ra vũ trụ và màn hình hologram.",
                        lighting_palette="Low-key obsidian, cyan hologram glow",
                    )
                ],
                scenes=[
                    GeneratedFilmScreenplayScene(
                        title="Tín hiệu từ Kepler-186f",
                        duration_sec=3,
                        location_heading="NGOẠI · TRẠM QUỸ ĐẠO · ĐÊM",
                        action_description="Máy quay lướt chậm qua vòm kính trạm quỹ đạo nơi Lyra quan sát màn hình.",
                        dialogue_text="Tần số này không phải nhiễu nền. Nó có chu kỳ lặp lại chính xác.",
                        shot_type="Toàn cảnh",
                        camera_angle="Ngang tầm mắt",
                        camera_movement="Dolly tiến chậm",
                        lighting="Neon xanh cyan tương phản cao",
                        mood="Huyền bí",
                        image_prompt="Wide cinematic sci-fi shot of dark orbital observation deck at night, cyan neon reflections, lone engineer at glass window",
                        video_prompt="Slow cinematic dolly forward through dark orbital station deck with soft cyan hologram shimmer",
                    ),
                    GeneratedFilmScreenplayScene(
                        title="Quyết định của chỉ huy",
                        duration_sec=3,
                        location_heading="NỘI · KHOANG ĐIỀU KHIỂN · ĐÊM",
                        action_description="Kael bước vào khoang điều khiển, nhìn màn hình hologram cùng Lyra.",
                        dialogue_text="Nếu mở cổng giải mã, toàn bộ lõi năng lượng sẽ kích hoạt. Cô chắc chắn chứ?",
                        shot_type="Trung cận",
                        camera_angle="Qua vai",
                        camera_movement="Pan nhẹ",
                        lighting="Ánh sáng màn hình hologram hắt lên khuôn mặt",
                        mood="Căng thẳng",
                        image_prompt="Medium close-up sci-fi control room at night, two crew members examining glowing cyan holographic signal, dramatic dark lighting",
                        video_prompt="Subtle camera pan between two characters looking at glowing cyan hologram in dark control room",
                    ),
                ],
            )
            return StructuredGenerationResult(
                data=film_out,  # type: ignore[arg-type]
                model=model or "gemini-test-mock",
                provider="gemini_text",
                usage=ProviderUsage(input_tokens=520, output_tokens=810, total_tokens=1330),
                raw_text=film_out.model_dump_json(),
            )

        raise AssertionError(f"Unsupported test schema: {response_schema}")

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(ok=True, status="CONNECTED", latency_ms=12, message="Mock OK")


@pytest.fixture()
def temp_db_session(tmp_path: Path) -> Generator[tuple[Session, sessionmaker], None, None]:
    db_file = tmp_path / "test_studio.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = factory()
    ensure_default_providers(session)
    try:
        yield session, factory
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def mock_provider() -> MockTextProviderForTests:
    return MockTextProviderForTests()


class MockVideoAnalysisProviderForTests(VideoAnalysisProvider):
    """TEST-ONLY mock multimodal video provider. Never used in production runtime."""

    def __init__(self, fail_with: ProviderError | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[dict[str, object]] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_video_analysis",
            display_name="Mock Gemini Video (Test Only)",
            capability="TRANSCRIPTION",
            supports_structured_output=True,
            supports_multimodal=True,
        )

    def is_configured(self) -> bool:
        return self.fail_with is None or self.fail_with.code != "PROVIDER_NOT_CONFIGURED"

    def analyze_video(
        self,
        *,
        video_path: str | None,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        keyframe_paths: list[str] | None = None,
        is_cancelled=None,
    ) -> StructuredGenerationResult[TModel]:
        self.calls.append(
            {
                "video_path": video_path,
                "keyframe_count": len(keyframe_paths or []),
                "model": model or "gemini-video-test-mock",
            }
        )
        if self.fail_with is not None:
            raise self.fail_with

        output = StructuredVideoAnalysisOutput(
            overview="Video kiểm thử ngắn 2 giây gồm 2 khung cảnh chuyển màu rõ rệt kèm âm thanh chuẩn.",
            hook_analysis="Giây đầu tiên sử dụng khung hình tương phản cao tạo điểm nhấn thị giác ngay lập tức.",
            story_structure="Mở đầu tương phản (0-1s) -> Chuyển cảnh trực diện sang phân đoạn kết (1-2s).",
            visual_style_analysis="Tương phản rõ giữa nền tối và mảng màu nổi, bố cục sạch.",
            camera_analysis="Khung hình tĩnh (Static frame), không rung lắc.",
            editing_rhythm_analysis="Cắt cứng (Hard cut) dứt khoát tại mốc 1 giây.",
            audio_analysis="Có tín hiệu âm thanh liên tục, không bị rè vỡ.",
            subtitles_analysis="Không có phụ đề gắn cứng trong khung hình.",
            cta_analysis="Video mẫu không chứa CTA.",
            strengths=["Chuyển cảnh rõ ràng tại đúng mốc 1.0s", "Khung hình sạch và dễ theo dõi"],
            weaknesses=["Thời lượng quá ngắn để phát triển mạch kể chuyện dài"],
            uncertainty_notes=[
                "Không có dữ liệu retention, lượt xem hay CTR thực tế từ nền tảng.",
                "Không thể xác định thiết bị quay gốc từ tệp đã nén.",
            ],
            style_dna=AnalyzedStyleDNA(
                effective_hook="Tương phản thị giác mạnh ngay giây đầu tiên",
                storytelling_pattern="Thiết lập thị giác -> Chuyển cảnh đối lập",
                visual_style="Tối giản, tương phản cao",
                editing_style="Hard cut nhịp nhanh 1.0s/cảnh",
                audio_signature="Âm thanh rõ, đều mức âm lượng",
                key_techniques=["High Contrast Opening", "Hard Cut 1s", "Static Framing"],
            ),
            overall_confidence="OBSERVED",
            transcript_language="vi",
            transcript_segments=[
                AnalyzedTranscriptSegment(
                    start_ms=0,
                    end_ms=1000,
                    text="Phân đoạn mở đầu kiểm thử.",
                    speaker="Voiceover",
                ),
                AnalyzedTranscriptSegment(
                    start_ms=1000,
                    end_ms=2000,
                    text="Phân đoạn chuyển cảnh kiểm thử.",
                    speaker="Voiceover",
                ),
            ],
            timeline_segments=[
                AnalyzedTimelineSegment(
                    start_ms=0,
                    end_ms=1000,
                    title="Khung hình mở đầu tương phản",
                    segment_role="HOOK",
                    transcript_excerpt="Phân đoạn mở đầu kiểm thử.",
                    visual_summary="Mảng hình đầu tiên có độ tương phản cao.",
                    camera_angle="Ngang tầm mắt",
                    camera_movement="Tĩnh (Static)",
                    editing_technique="Mở đầu trực diện",
                    audio_notes="Âm thanh ổn định.",
                    creative_lesson="Mở khung hình đầu rõ chủ thể ngay lập tức không cần fade-in chậm.",
                    confidence="OBSERVED",
                ),
                AnalyzedTimelineSegment(
                    start_ms=1000,
                    end_ms=2000,
                    title="Cắt chuyển cảnh tương phản màu",
                    segment_role="BODY",
                    transcript_excerpt="Phân đoạn chuyển cảnh kiểm thử.",
                    visual_summary="Chuyển sang tông màu đối lập dứt khoát.",
                    camera_angle="Toàn cảnh",
                    camera_movement="Tĩnh (Static)",
                    editing_technique="Hard cut 1 giây",
                    audio_notes="Âm thanh nối tiếp mượt.",
                    creative_lesson="Dùng hard cut chuyển tông màu giúp giữ nhịp thị giác tỉnh táo.",
                    confidence="OBSERVED",
                ),
            ],
            creative_insights=[
                AnalyzedInsightItem(
                    category="HOOK",
                    title="Mở đầu trực diện không fade-in",
                    finding="Khung hình đầu tiên xuất hiện rõ ràng ngay tại 00:00.",
                    lesson="Bắt đầu video ngắn ngay bằng hình ảnh điểm nhấn thay vì màn hình đen.",
                    insight_type="OBSERVED",
                    confidence_note="Quan sát trực tiếp từ giây 00:00 đến 00:01.",
                    start_ms=0,
                    end_ms=1000,
                    prompt_fragment="Immediate high-contrast opening frame, zero black fade-in",
                ),
                AnalyzedInsightItem(
                    category="EDITING",
                    title="Cắt cứng chuyển tông màu",
                    finding="Chuyển cảnh dứt khoát tại mốc 00:01 không dùng hiệu ứng thừa.",
                    lesson="Dùng hard cut sạch khi đổi ý hoặc đổi bối cảnh để giữ nhịp gọn.",
                    insight_type="OBSERVED",
                    confidence_note="Quan sát trực tiếp sự thay đổi khung hình tại 1000ms.",
                    start_ms=1000,
                    end_ms=2000,
                    prompt_fragment="Clean hard cut transition with color contrast shift",
                ),
            ],
        )
        return StructuredGenerationResult(
            data=output,  # type: ignore[arg-type]
            model=model or "gemini-video-test-mock",
            provider="gemini_video_analysis",
            usage=ProviderUsage(input_tokens=850, output_tokens=620, total_tokens=1470),
            raw_text=output.model_dump_json(),
        )


@pytest.fixture()
def mock_video_provider() -> MockVideoAnalysisProviderForTests:
    return MockVideoAnalysisProviderForTests()


class MockImageProviderForTests(ImageGenerationProvider):
    """TEST-ONLY mock image provider returning real valid PNG bytes via Pillow."""

    def __init__(self, fail_with: ProviderError | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[dict[str, object]] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_image",
            display_name="Mock Gemini Image (Test Only)",
            capability="IMAGE",
            supports_multimodal=True,
        )

    def is_configured(self) -> bool:
        return self.fail_with is None or self.fail_with.code != "PROVIDER_NOT_CONFIGURED"

    def generate_images(
        self,
        *,
        prompt: str,
        aspect_ratio: str = "16:9",
        num_candidates: int = 2,
        reference_image_paths: list[str] | None = None,
        style_hint: str | None = None,
        model: str | None = None,
    ) -> ImageGenerationResult:
        import io
        from PIL import Image

        self.calls.append(
            {
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "num_candidates": num_candidates,
                "reference_image_paths": list(reference_image_paths or []),
                "style_hint": style_hint,
                "model": model or "gemini-image-test-mock",
            }
        )
        if self.fail_with is not None:
            raise self.fail_with

        size = (320, 180) if aspect_ratio == "16:9" else (240, 240)
        palette = [(34, 48, 72), (58, 46, 98), (32, 82, 92), (44, 72, 62)]
        images: list[GeneratedImageItem] = []
        for idx in range(max(1, min(num_candidates, 4))):
            img = Image.new("RGB", size, color=palette[idx % len(palette)])
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            images.append(
                GeneratedImageItem(
                    image_bytes=buf.getvalue(),
                    mime_type="image/png",
                    width=size[0],
                    height=size[1],
                )
            )
        return ImageGenerationResult(
            images=images,
            model=model or "gemini-image-test-mock",
            provider="gemini_image",
            usage=ProviderUsage(
                input_tokens=160 * len(images),
                output_tokens=240 * len(images),
                total_tokens=400 * len(images),
                raw={"images_generated": len(images)},
            ),
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True,
            status="CONNECTED",
            latency_ms=15,
            message="Mock Image OK",
            available_models=["gemini-2.5-flash-image"],
        )


@pytest.fixture()
def mock_image_provider() -> MockImageProviderForTests:
    return MockImageProviderForTests()


class MockVideoGenerationProviderForTests(VideoGenerationProvider):
    """TEST-ONLY mock Veo provider creating real synthetic MP4 files via FFmpeg."""

    def __init__(self, fail_with: ProviderError | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[dict[str, object]] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="google_veo",
            display_name="Mock Veo Video (Test Only)",
            capability="VIDEO",
            supports_multimodal=True,
        )

    def capability_spec(self) -> VideoCapabilitySpec:
        return VideoCapabilitySpec(
            provider_key="google_veo",
            display_name="Mock Veo Video (Test Only)",
            supported_aspect_ratios=["16:9", "9:16"],
            supported_durations_sec=[4, 6, 8],
            supported_resolutions=["720p", "1080p"],
            supports_image_to_video=True,
            supports_negative_prompt=True,
            supports_camera_control=False,
            supports_character_lock=False,
            max_takes_per_request=2,
        )

    def is_configured(self) -> bool:
        return self.fail_with is None or self.fail_with.code != "PROVIDER_NOT_CONFIGURED"

    def generate_videos(
        self,
        *,
        prompt: str,
        output_dir: str,
        aspect_ratio: str = "16:9",
        duration_seconds: int = 6,
        resolution: str = "720p",
        num_takes: int = 1,
        reference_image_path: str | None = None,
        negative_prompt: str | None = None,
        model: str | None = None,
        on_task_started=None,
    ) -> VideoGenerationResult:
        import subprocess
        from app.core.storage import detect_ffmpeg

        self.calls.append(
            {
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "duration_seconds": duration_seconds,
                "resolution": resolution,
                "num_takes": num_takes,
                "reference_image_path": reference_image_path,
            }
        )
        if on_task_started:
            on_task_started("operations/mock-veo-task-123")
        if self.fail_with is not None:
            raise self.fail_with

        ffmpeg_bin = str(detect_ffmpeg().get("ffmpeg_path") or "ffmpeg")
        out_p = Path(output_dir)
        out_p.mkdir(parents=True, exist_ok=True)
        clips: list[GeneratedVideoClip] = []
        colors = ["#1b2028", "#2a039d"]
        size = "640x360" if aspect_ratio == "16:9" else "360x640"
        for idx in range(max(1, min(num_takes, 2))):
            dest = out_p / f"mock_veo_take_{idx + 1}.mp4"
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f", "lavfi",
                    "-i", f"color=c={colors[idx % len(colors)]}:s={size}:r=24:d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(dest),
                ],
                capture_output=True,
                check=True,
            )
            clips.append(
                GeneratedVideoClip(
                    file_path=str(dest),
                    mime_type="video/mp4",
                    provider_task_id="operations/mock-veo-task-123",
                )
            )
        return VideoGenerationResult(
            clips=clips,
            model=model or "veo-test-mock",
            provider="google_veo",
            provider_task_id="operations/mock-veo-task-123",
            usage=ProviderUsage(raw={"videos_generated": len(clips)}),
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(ok=True, status="CONNECTED", latency_ms=20, message="Mock Veo OK")


class MockAudioGenerationProviderForTests(AudioGenerationProvider):
    """TEST-ONLY mock Gemini TTS provider returning a real 1.5s sine-wave WAV."""

    def __init__(self, fail_with: ProviderError | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[dict[str, object]] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="vietnamese_tts",
            display_name="Mock Gemini TTS (Test Only)",
            capability="AUDIO",
        )

    def is_configured(self) -> bool:
        return self.fail_with is None or self.fail_with.code != "PROVIDER_NOT_CONFIGURED"

    def list_voices(self) -> list[TTSVoiceOption]:
        return [
            TTSVoiceOption("Kore", "Kore — Giọng kiểm thử", "Kiểm thử tiếng Việt"),
            TTSVoiceOption("Aoede", "Aoede — Giọng ấm áp", "Kiểm thử đa nhân vật"),
        ]

    def synthesize_speech(
        self,
        *,
        text: str,
        voice_id: str = "Kore",
        language_code: str = "vi-VN",
        style_instruction: str | None = None,
        multi_speaker_voices: dict[str, str] | None = None,
        model: str | None = None,
    ) -> AudioSynthesisResult:
        import io
        import math
        import struct
        import wave

        self.calls.append({"text": text, "voice_id": voice_id, "language_code": language_code})
        if self.fail_with is not None:
            raise self.fail_with

        rate = 24000
        dur = 1.5
        n_frames = int(rate * dur)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            frames = bytearray()
            for i in range(n_frames):
                sample = int(8000 * math.sin(2.0 * math.pi * 440.0 * i / rate))
                frames.extend(struct.pack("<h", sample))
            wf.writeframes(bytes(frames))

        return AudioSynthesisResult(
            audio_bytes=buf.getvalue(),
            mime_type="audio/wav",
            model=model or "gemini-tts-test-mock",
            provider="vietnamese_tts",
            voice_id=voice_id,
            usage=ProviderUsage(input_tokens=45, output_tokens=120, total_tokens=165),
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(ok=True, status="CONNECTED", latency_ms=10, message="Mock TTS OK")


@pytest.fixture()
def mock_video_gen_provider() -> MockVideoGenerationProviderForTests:
    return MockVideoGenerationProviderForTests()


@pytest.fixture()
def mock_audio_provider() -> MockAudioGenerationProviderForTests:
    return MockAudioGenerationProviderForTests()


@pytest.fixture()
def client(
    temp_db_session: tuple[Session, sessionmaker],
    mock_provider: MockTextProviderForTests,
    mock_video_provider: MockVideoAnalysisProviderForTests,
    mock_image_provider: MockImageProviderForTests,
    mock_video_gen_provider: MockVideoGenerationProviderForTests,
    mock_audio_provider: MockAudioGenerationProviderForTests,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    _session, factory = temp_db_session
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_text_provider_dep] = lambda: mock_provider
    app.dependency_overrides[get_video_analysis_provider_dep] = lambda: mock_video_provider
    app.dependency_overrides[get_image_provider_dep] = lambda: mock_image_provider
    app.dependency_overrides[get_video_provider_dep] = lambda: mock_video_gen_provider
    app.dependency_overrides[get_audio_provider_dep] = lambda: mock_audio_provider

    with TestClient(app) as test_client:
        yield test_client
