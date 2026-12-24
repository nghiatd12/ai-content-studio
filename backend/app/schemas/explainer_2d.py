from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ExplainerThemeKey = Literal[
    "BIO_FILTRATION_GARDEN",
    "AQUAPONICS_LOOP",
    "SOLAR_MICROGRID",
    "WATER_CYCLE_BASIN",
]

TimingProvenanceLiteral = Literal[
    "PROVIDER_SYNCED",
    "AUDIO_ANALYSIS_DRAFT",
    "USER_EDITED",
]

CompositionPresetLiteral = Literal[
    "WIDE_EXPLAINER",
    "DETAILED_CUTAWAY",
    "TOP_DOWN_PROCESS",
    "EQUIPMENT_CLOSEUP",
    "FULL_PROCESS_DIAGRAM",
]

ExplainerTransitionLiteral = Literal[
    "CAMERA_PAN",
    "CAMERA_ZOOM",
    "OBJECT_TRANSITION",
    "DIAGRAM_TRANSITION",
    "STEP_INDICATOR_TRANSITION",
]

CharacterActionLiteral = Literal[
    "IDLE",
    "WALK",
    "WALKING",
    "POINT",
    "POINTING",
    "INSPECT",
    "INSPECTING",
    "OPERATE_VALVE",
    "OPERATING_EQUIPMENT",
    "EXPLAINING",
    "REACTING",
    "CARRY",
    "CELEBRATE",
]


class Explainer2DStepInput(BaseModel):
    step_number: int = Field(..., ge=1, le=20)
    step_label: str = Field(..., min_length=1, max_length=80)
    title: str = Field(..., min_length=2, max_length=120)
    purpose: str = Field(default="", max_length=300)
    duration_seconds: float = Field(default=9.0, ge=3.0, le=25.0)
    narration_segment: str = Field(..., min_length=2, max_length=1000)
    caption_phrases: list[str] = Field(default_factory=list)
    composition_preset: CompositionPresetLiteral | None = None
    transition_in: ExplainerTransitionLiteral | None = None
    camera_motion: Literal["PAN_X", "ZOOM_CUTAWAY", "HOLD_STEADY", "REVEAL_WIDE"] = "PAN_X"
    water_state: Literal["TURBID", "FILTERING", "CLEAN", "OXYGENATED"] = "FILTERING"
    character_action: CharacterActionLiteral = "POINTING"
    highlight_objects: list[str] = Field(default_factory=list)
    cause_label: str | None = None
    effect_label: str | None = None
    callout_text: str | None = None
    metric_label: str | None = None
    metric_value: str | None = None
    metric_progress_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    data_kind: Literal["VERIFIED_SOURCE", "ILLUSTRATIVE"] = "ILLUSTRATIVE"
    data_source_note: str | None = None


class Explainer2DGenerateRequest(BaseModel):
    topic: str = Field(
        default="Hành Trình Nước Sạch & Năng Lượng Mặt Trời Tuần Hoàn Khép Kín",
        min_length=2,
        max_length=255,
    )
    theme_key: ExplainerThemeKey = "BIO_FILTRATION_GARDEN"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[15, 24, 30] = 30
    target_duration_seconds: float = Field(default=72.0, ge=12.0, le=180.0)
    timing_provenance: TimingProvenanceLiteral = "AUDIO_ANALYSIS_DRAFT"
    custom_steps: list[Explainer2DStepInput] = Field(default_factory=list)


class Explainer2DScenePatchRequest(BaseModel):
    title: str | None = None
    duration_seconds: float | None = Field(default=None, ge=2.0, le=25.0)
    narration_segment: str | None = None
    composition_preset: CompositionPresetLiteral | None = None
    transition_in: ExplainerTransitionLiteral | None = None
    camera_motion: Literal["PAN_X", "ZOOM_CUTAWAY", "HOLD_STEADY", "REVEAL_WIDE"] | None = None
    water_state: Literal["TURBID", "FILTERING", "CLEAN", "OXYGENATED"] | None = None
    character_action: CharacterActionLiteral | None = None
    caption_phrases: list[str] | None = None
    timing_provenance: TimingProvenanceLiteral | None = None


class Explainer2DRenderRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    preset: Literal["PREVIEW_540P", "FINAL_1080P"] = "FINAL_1080P"
    fps: Literal[15, 24, 30] = 30
    generate_contact_sheet: bool = True


class Explainer2DQACheck(BaseModel):
    check_key: str
    label: str
    status: Literal["PASS", "WARNING", "FAIL"]
    detail: str


class Explainer2DRenderResponse(BaseModel):
    project_id: str
    production_mode: str = "EXPLAINER_2D"
    preset: str
    width: int
    height: int
    fps: int
    render_output: dict[str, Any]
    contact_sheet_url: str | None = None
    contact_sheet_path: str | None = None
    qa_overall_status: Literal["PASS", "PASS_WITH_WARNINGS", "FAIL"]
    qa_checks: list[Explainer2DQACheck]
