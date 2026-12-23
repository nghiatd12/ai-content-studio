export function formatDateTimeVN(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const dt = new Date(iso);
    return new Intl.DateTimeFormat('vi-VN', {
      timeZone: 'Asia/Ho_Chi_Minh',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(dt);
  } catch {
    return iso;
  }
}

export function formatDuration(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / Math.pow(1024, idx);
  return `${value.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return new Intl.NumberFormat('vi-VN').format(value);
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'AS';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export const PROJECT_STATUS_LABELS: Record<string, { label: string; tone: 'neutral' | 'primary' | 'secondary' | 'success' | 'warning' | 'error' }> = {
  DRAFT: { label: 'Bản nháp', tone: 'neutral' },
  RESEARCHING: { label: 'Đang nghiên cứu AI', tone: 'primary' },
  SCRIPT_REVIEW: { label: 'Chờ duyệt kịch bản', tone: 'warning' },
  SCRIPT_APPROVED: { label: 'Đã duyệt kịch bản', tone: 'success' },
  STORYBOARD_REVIEW: { label: 'Đang phân cảnh', tone: 'primary' },
  STORYBOARD_APPROVED: { label: 'Đã duyệt phân cảnh', tone: 'success' },
  VISUAL_REVIEW: { label: 'Duyệt hình ảnh', tone: 'secondary' },
  VISUAL_APPROVED: { label: 'Đã duyệt hình ảnh', tone: 'success' },
  VIDEO_GENERATION: { label: 'Đang tạo video', tone: 'primary' },
  TAKE_REVIEW: { label: 'Chọn bản quay (Take)', tone: 'warning' },
  AUDIO_PRODUCTION: { label: 'Sản xuất âm thanh', tone: 'secondary' },
  EDITING: { label: 'Đang dựng hậu kỳ', tone: 'primary' },
  FINAL_REVIEW: { label: 'Duyệt bản cuối', tone: 'warning' },
  COMPLETED: { label: 'Hoàn thành', tone: 'success' },
  FAILED: { label: 'Gặp lỗi', tone: 'error' },
  CANCELLED: { label: 'Đã hủy', tone: 'neutral' },
  PAUSED: { label: 'Tạm dừng', tone: 'neutral' },
};

export const CONTENT_MODE_LABELS: Record<string, string> = {
  KNOWLEDGE_BASED: 'Chia sẻ kiến thức',
  PERSONAL_EXPERIENCE: 'Chia sẻ kinh nghiệm',
  CREATIVE_STORYTELLING: 'Kể chuyện sáng tạo',
};

export const PLATFORM_LABELS: Record<string, string> = {
  YOUTUBE: 'YouTube',
  TIKTOK: 'TikTok',
  SHORTS: 'YouTube Shorts',
  FACEBOOK_REELS: 'Facebook Reels',
  PODCAST: 'Podcast / Video dài',
  OTHER: 'Khác',
};

export const JOB_STATUS_LABELS: Record<string, { label: string; tone: 'neutral' | 'primary' | 'secondary' | 'success' | 'warning' | 'error' }> = {
  PENDING: { label: 'Khởi tạo', tone: 'neutral' },
  QUEUED: { label: 'Đang chờ', tone: 'warning' },
  RUNNING: { label: 'Đang chạy', tone: 'primary' },
  WAITING_PROVIDER: { label: 'Chờ nhà cung cấp', tone: 'secondary' },
  SUCCEEDED: { label: 'Hoàn thành', tone: 'success' },
  FAILED: { label: 'Thất bại', tone: 'error' },
  CANCELLED: { label: 'Đã hủy', tone: 'neutral' },
};

export const IMPLEMENTATION_STATUS_LABELS: Record<string, { label: string; tone: 'success' | 'warning' | 'neutral' | 'secondary' }> = {
  IMPLEMENTED: { label: 'Đã triển khai', tone: 'success' },
  CONFIGURED_PROBE_ONLY: { label: 'Sẵn sàng kiểm tra cục bộ', tone: 'secondary' },
  NOT_IMPLEMENTED: { label: 'Chưa triển khai', tone: 'neutral' },
};

export function formatMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || ms < 0) return '00:00';
  const totalSec = Math.floor(ms / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export const INGEST_STATUS_LABELS: Record<
  string,
  { label: string; tone: 'neutral' | 'primary' | 'secondary' | 'success' | 'warning' | 'error' }
> = {
  IMPORTED: { label: 'Sẵn sàng phân tích', tone: 'secondary' },
  NEEDS_MEDIA_UPLOAD: { label: 'Cần tải tệp video', tone: 'warning' },
  MEDIA_VALIDATION: { label: 'Đang kiểm tra media', tone: 'primary' },
  EXTRACTING: { label: 'Đang tách âm thanh', tone: 'primary' },
  TRANSCRIBING: { label: 'Đang bóc tách lời thoại', tone: 'primary' },
  KEYFRAME_EXTRACTION: { label: 'Đang trích xuất keyframe', tone: 'primary' },
  ANALYZING: { label: 'AI đang phân tích', tone: 'primary' },
  REPORT_REVIEW: { label: 'Chờ duyệt báo cáo', tone: 'success' },
  PARTIAL_ANALYSIS: { label: 'Phân tích một phần', tone: 'warning' },
  SAVING_KNOWLEDGE: { label: 'Đang lưu kiến thức', tone: 'primary' },
  COMPLETED: { label: 'Đã duyệt bài học', tone: 'success' },
  FAILED: { label: 'Thất bại', tone: 'error' },
};

export const CONFIDENCE_LABELS: Record<
  string,
  { label: string; tone: 'success' | 'warning' | 'neutral' }
> = {
  OBSERVED: { label: 'Quan sát trực tiếp', tone: 'success' },
  INFERRED: { label: 'Suy luận kỹ thuật', tone: 'warning' },
  UNKNOWN: { label: 'Chưa đủ bằng chứng', tone: 'neutral' },
};

export const INSIGHT_CATEGORY_LABELS: Record<string, string> = {
  HOOK: 'Hook mở đầu',
  STORYTELLING: 'Kể chuyện',
  CAMERA: 'Góc máy & Chuyển động',
  VISUAL_LIGHTING: 'Hình ảnh & Ánh sáng',
  COLOR_GRADING: 'Chỉnh màu',
  EDITING: 'Kỹ thuật dựng',
  AUDIO: 'Âm thanh & Nhạc',
  SUBTITLES: 'Phụ đề & Chữ',
  OVERALL_STYLE: 'Phong cách tổng thể',
};
