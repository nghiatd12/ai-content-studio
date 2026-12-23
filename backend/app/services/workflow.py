from __future__ import annotations

from app.models.enums import ProjectStatus

ALLOWED_PROJECT_TRANSITIONS: dict[ProjectStatus, set[ProjectStatus]] = {
    ProjectStatus.DRAFT: {
        ProjectStatus.RESEARCHING,
        ProjectStatus.SCRIPT_REVIEW,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.RESEARCHING: {
        ProjectStatus.SCRIPT_REVIEW,
        ProjectStatus.FAILED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.SCRIPT_REVIEW: {
        ProjectStatus.RESEARCHING,
        ProjectStatus.SCRIPT_APPROVED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.SCRIPT_APPROVED: {
        ProjectStatus.SCRIPT_REVIEW,
        ProjectStatus.STORYBOARD_REVIEW,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.STORYBOARD_REVIEW: {
        ProjectStatus.STORYBOARD_APPROVED,
        ProjectStatus.SCRIPT_REVIEW,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.STORYBOARD_APPROVED: {
        ProjectStatus.VISUAL_REVIEW,
        ProjectStatus.STORYBOARD_REVIEW,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.VISUAL_REVIEW: {
        ProjectStatus.VISUAL_APPROVED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.VISUAL_APPROVED: {
        ProjectStatus.VIDEO_GENERATION,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.VIDEO_GENERATION: {
        ProjectStatus.TAKE_REVIEW,
        ProjectStatus.FAILED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.TAKE_REVIEW: {
        ProjectStatus.AUDIO_PRODUCTION,
        ProjectStatus.VIDEO_GENERATION,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.AUDIO_PRODUCTION: {
        ProjectStatus.EDITING,
        ProjectStatus.FAILED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.EDITING: {
        ProjectStatus.FINAL_REVIEW,
        ProjectStatus.FAILED,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.FINAL_REVIEW: {
        ProjectStatus.COMPLETED,
        ProjectStatus.EDITING,
        ProjectStatus.PAUSED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.COMPLETED: {
        ProjectStatus.FINAL_REVIEW,
    },
    ProjectStatus.FAILED: {
        ProjectStatus.DRAFT,
        ProjectStatus.RESEARCHING,
        ProjectStatus.SCRIPT_REVIEW,
    },
    ProjectStatus.PAUSED: {
        ProjectStatus.DRAFT,
        ProjectStatus.RESEARCHING,
        ProjectStatus.SCRIPT_REVIEW,
        ProjectStatus.SCRIPT_APPROVED,
        ProjectStatus.CANCELLED,
    },
    ProjectStatus.CANCELLED: {
        ProjectStatus.DRAFT,
    },
}


class WorkflowTransitionError(ValueError):
    def __init__(self, current: str, target: str) -> None:
        self.current = current
        self.target = target
        super().__init__(
            f"Không thể chuyển trạng thái dự án trực tiếp từ '{current}' sang '{target}'."
        )


def validate_project_transition(current_status: str, target_status: str) -> None:
    if current_status == target_status:
        return
    try:
        curr = ProjectStatus(current_status)
        tgt = ProjectStatus(target_status)
    except ValueError as exc:
        raise WorkflowTransitionError(current_status, target_status) from exc

    allowed = ALLOWED_PROJECT_TRANSITIONS.get(curr, set())
    if tgt not in allowed:
        raise WorkflowTransitionError(current_status, target_status)
