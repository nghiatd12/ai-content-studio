import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import type { DashboardSummary } from '../types/api';
import {
  formatDateTimeVN,
  formatDuration,
  formatNumber,
  JOB_STATUS_LABELS,
  PLATFORM_LABELS,
  PROJECT_STATUS_LABELS,
} from '../utils/format';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

export function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDashboard();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải dữ liệu tổng quan.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) {
    return <LoadingCard label="Đang tải tổng quan không gian làm việc..." />;
  }

  if (error || !data) {
    return <ErrorBanner message={error || 'Không tải được dữ liệu tổng quan.'} onRetry={load} />;
  }

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left / Center Primary Studio Workspace (8 cols) */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        {/* Welcome Header */}
        <section className="flex flex-wrap items-center justify-between gap-gutter-lg">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">
              Xin chào, {data.profile_name}
            </h1>
            <p className="font-body text-body-md text-on-surface-muted">
              {data.total_projects} dự án đã lưu cục bộ · {data.approved_scripts} kịch bản đã duyệt ·{' '}
              {data.gemini_configured
                ? `Gemini API đã cấu hình (${data.gemini_model ?? 'mặc định'})`
                : 'Chưa cấu hình GEMINI_API_KEY trong .env'}
            </p>
          </div>

          <button
            type="button"
            onClick={() => navigate('/knowledge-studio?new=1')}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-lg transition-opacity duration-state-change"
          >
            <Icon name="add" className="text-[18px]" />
            <span>Tạo dự án mới</span>
          </button>
        </section>

        {/* Gemini Missing Key Callout (honest guidance) */}
        {!data.gemini_configured && (
          <div className="bg-[#231D12] border border-warning/40 rounded-md p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <Icon name="key" className="text-warning text-[20px] mt-0.5 shrink-0" />
              <div className="flex flex-col gap-0.5">
                <span className="font-label text-label-lg text-[#F6C86E]">
                  Chưa phát hiện khóa GEMINI_API_KEY ở backend
                </span>
                <p className="font-body text-body-sm text-on-surface-muted">
                  Bạn vẫn có thể tạo và quản lý dự án cục bộ. Để dùng AI tạo kịch bản thật trong Studio kiến thức, hãy cấu hình <code className="font-mono text-on-surface">GEMINI_API_KEY</code> trong tệp <code className="font-mono text-on-surface">.env</code>.
                </p>
              </div>
            </div>
            <Link
              to="/ai-providers"
              className="px-3 py-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface shrink-0"
            >
              Hướng dẫn cấu hình
            </Link>
          </div>
        )}

        {/* Two Prominent Creation Cards matching Stitch */}
        <section aria-label="Bắt đầu sản xuất mới" className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg items-stretch">
          <article className="bg-panel border border-border rounded-lg p-gutter-xl flex flex-col justify-between gap-gutter-lg hover:border-secondary transition-colors duration-state-change">
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between gap-2">
                <div className="w-10 h-10 rounded bg-secondary-container border border-border flex items-center justify-center shrink-0">
                  <Icon name="psychology" className="text-secondary text-[20px]" />
                </div>
                <Badge tone="secondary">Kiến thức &amp; Công nghệ · M1</Badge>
              </div>
              <div className="flex flex-col gap-1">
                <h2 className="font-headline text-headline-md text-on-panel">
                  Tạo video chia sẻ kiến thức
                </h2>
                <p className="font-body text-body-md text-on-surface-muted">
                  Nhập chủ đề, thêm tài liệu nguồn, gọi Gemini API tạo Content Brief, dàn ý, kịch bản có cấu trúc, biên tập theo phiên bản và duyệt.
                </p>
              </div>
            </div>

            <footer className="flex items-center justify-between gap-2 pt-3 border-t border-border">
              <span className="font-mono text-mono-xs text-on-surface-muted whitespace-nowrap">16:9 · 9:16</span>
              <button
                type="button"
                onClick={() => navigate('/knowledge-studio')}
                className="shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-md transition-colors duration-state-change"
              >
                <span>Bắt đầu tạo video</span>
                <Icon name="arrow_forward" className="text-[16px]" />
              </button>
            </footer>
          </article>

          <article className="bg-panel border border-border rounded-lg p-gutter-xl flex flex-col justify-between gap-gutter-lg hover:border-primary transition-colors duration-state-change">
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between gap-2">
                <div className="w-10 h-10 rounded bg-primary-container border border-border flex items-center justify-center shrink-0">
                  <Icon name="movie_filter" className="text-primary text-[20px]" />
                </div>
                <Badge tone="primary">Điện ảnh &amp; Kể chuyện · M8</Badge>
              </div>
              <div className="flex flex-col gap-1">
                <h2 className="font-headline text-headline-md text-on-panel">Tạo phim AI</h2>
                <p className="font-body text-body-md text-on-surface-muted">
                  Story Bible, Character Bible, kịch bản đa phân cảnh và quy trình đồng nhất nhân vật điện ảnh (lộ trình Milestone M8).
                </p>
              </div>
            </div>

            <footer className="flex items-center justify-between gap-2 pt-3 border-t border-border">
              <span className="font-mono text-mono-xs text-on-surface-muted whitespace-nowrap">Lộ trình M8</span>
              <button
                type="button"
                onClick={() => navigate('/ai-film-studio')}
                className="shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md transition-colors duration-state-change"
              >
                <span>Xem lộ trình</span>
                <Icon name="arrow_forward" className="text-[16px]" />
              </button>
            </footer>
          </article>
        </section>

        {/* Recent Projects from SQLite */}
        <section className="flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-headline-md text-on-surface">Dự án gần đây</h2>
            <Link
              to="/projects"
              className="inline-flex items-center gap-1 text-on-surface-muted hover:text-on-surface font-label text-label-md transition-colors duration-state-change"
            >
              <span>Xem tất cả ({data.total_projects})</span>
              <Icon name="chevron_right" className="text-[16px]" />
            </Link>
          </div>

          {data.recent_projects.length === 0 ? (
            <Panel className="p-8 flex flex-col items-center justify-center text-center gap-3">
              <Icon name="folder_open" className="text-on-surface-muted text-[28px]" />
              <div className="flex flex-col gap-1">
                <span className="font-title text-title-lg text-on-surface">
                  Chưa có dự án nào trong cơ sở dữ liệu
                </span>
                <p className="font-body text-body-sm text-on-surface-muted max-w-md">
                  Hãy tạo dự án Kiến thức đầu tiên để nhập chủ đề và biên soạn kịch bản với Gemini API. Mọi dữ liệu sẽ được lưu cục bộ trong SQLite.
                </p>
              </div>
              <button
                type="button"
                onClick={() => navigate('/knowledge-studio?new=1')}
                className="mt-1 inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md"
              >
                <Icon name="add" className="text-[16px]" />
                <span>Tạo dự án kiến thức đầu tiên</span>
              </button>
            </Panel>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg">
              {data.recent_projects.map((proj) => {
                const st = PROJECT_STATUS_LABELS[proj.status] ?? { label: proj.status, tone: 'neutral' as const };
                return (
                  <Link
                    key={proj.id}
                    to={`/knowledge-studio?projectId=${proj.id}`}
                    className="group bg-panel border border-border rounded-md p-4 hover:border-secondary transition-colors duration-state-change flex flex-col justify-between gap-3"
                  >
                    <div className="flex flex-col gap-2">
                      <div className="flex items-center justify-between gap-2">
                        <Badge tone={proj.project_type === 'AI_FILM' ? 'primary' : 'secondary'}>
                          {proj.project_type === 'AI_FILM' ? 'Phim AI' : 'Kiến thức'}
                        </Badge>
                        <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
                          {formatDuration(proj.target_duration_sec)}
                        </span>
                      </div>
                      <h3 className="font-title text-title-md text-on-panel line-clamp-2 group-hover:text-secondary transition-colors">
                        {proj.title}
                      </h3>
                      <span className="font-mono text-mono-xs text-on-surface-muted">
                        {PLATFORM_LABELS[proj.platform] ?? proj.platform} · {proj.aspect_ratio} · {proj.sections_count} phân đoạn
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2 pt-2 border-t border-border">
                      <Badge tone={st.tone}>{st.label}</Badge>
                      <span className="font-body text-body-sm text-on-surface-muted">
                        {formatDateTimeVN(proj.updated_at)}
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* Recent Videos (Honest M7 empty state) */}
        <section className="flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-headline-md text-on-surface">Video gần đây</h2>
            <Link
              to="/video-library"
              className="inline-flex items-center gap-1 text-on-surface-muted hover:text-on-surface font-label text-label-md"
            >
              <span>Mở thư viện</span>
              <Icon name="chevron_right" className="text-[16px]" />
            </Link>
          </div>
          <Panel className="p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded bg-elevated border border-border flex items-center justify-center text-on-surface-muted">
                <Icon name="video_library" className="text-[20px]" />
              </div>
              <div className="flex flex-col">
                <span className="font-title text-title-md text-on-surface">
                  Chưa có video xuất bản cục bộ
                </span>
                <span className="font-body text-body-sm text-on-surface-muted">
                  Luồng dựng video và xuất MP4 bằng FFmpeg sẽ được triển khai ở Milestone M7.
                </span>
              </div>
            </div>
            <Badge tone="neutral">
              {data.ffmpeg_available ? 'FFmpeg đã sẵn sàng' : 'Chưa cài FFmpeg'}
            </Badge>
          </Panel>
        </section>
      </div>

      {/* Right Studio Telemetry Column (4 cols) */}
      <aside aria-label="Thông số Studio" className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        {/* Active AI Generation Jobs */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Icon name="bolt" className="text-primary text-[18px]" />
              <h2 className="font-headline text-title-lg text-on-panel">Tác vụ AI đang chạy</h2>
            </div>
            <Link to="/generation-center" className="font-label text-label-md text-primary hover:underline">
              Hàng đợi
            </Link>
          </header>

          {data.active_jobs.length === 0 ? (
            <div className="p-4 rounded bg-elevated/60 border border-border text-center">
              <p className="font-body text-body-sm text-on-surface-muted">
                Không có tác vụ nào đang chạy. ({data.completed_jobs_count} tác vụ đã hoàn thành gần đây.)
              </p>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {data.active_jobs.map((job) => (
                <div key={job.id} className="p-3 rounded bg-elevated border border-border flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-title text-title-md text-on-elevated truncate">{job.job_type}</span>
                    <span className="font-mono text-mono-sm text-primary tabular-nums">{job.progress}%</span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-background overflow-hidden">
                    <div className="h-full bg-primary rounded-full" style={{ width: `${job.progress}%` }} />
                  </div>
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    {job.provider} · {job.model ?? 'chưa chỉ định'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Panel>

        {/* Real AI Usage Summary */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Mức sử dụng AI thực tế</h2>
            <Link to="/usage-costs" className="font-label text-label-md text-secondary hover:underline">
              Chi tiết
            </Link>
          </header>

          <div className="flex items-baseline justify-between gap-2">
            <div className="flex items-baseline gap-1.5">
              <span className="font-mono text-[24px] font-semibold text-on-surface tabular-nums">
                {formatNumber(data.usage_this_month.total_tokens)}
              </span>
              <span className="font-mono text-mono-xs text-on-surface-muted">token</span>
            </div>
            <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
              {data.usage_this_month.total_estimated_cost_usd !== null
                ? `\$${data.usage_this_month.total_estimated_cost_usd.toFixed(4)}`
                : 'Chi phí: Chưa xác định'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 pt-3 border-t border-border">
            <div className="p-2.5 rounded bg-elevated border border-border flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-muted">Tổng lượt gọi API</span>
              <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                {formatNumber(data.usage_this_month.total_requests)}
              </span>
            </div>
            <div className="p-2.5 rounded bg-elevated border border-border flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-muted">Token đầu ra</span>
              <span className="font-mono text-mono-sm text-secondary tabular-nums">
                {formatNumber(data.usage_this_month.total_output_tokens)}
              </span>
            </div>
          </div>
        </Panel>

        {/* Recent Activity Feed from DB */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Hoạt động gần đây</h2>
            <span className="font-mono text-mono-xs text-on-surface-muted">SQLite Live</span>
          </header>

          {data.recent_activities.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Chưa có hoạt động nào được ghi nhận. Khi bạn tạo kịch bản hoặc duyệt nội dung, nhật ký thực tế sẽ hiển thị tại đây.
            </p>
          ) : (
            <div className="flex flex-col gap-3">
              {data.recent_activities.map((act) => {
                const st = JOB_STATUS_LABELS[act.status] ?? { label: act.status, tone: 'neutral' as const };
                return (
                  <div key={act.id} className="flex items-start justify-between gap-3 pb-3 border-b border-border last:border-b-0 last:pb-0">
                    <div className="flex flex-col gap-0.5 min-w-0">
                      <span className="font-label text-label-md text-on-surface truncate">
                        {act.title}
                      </span>
                      <span className="font-body text-body-sm text-on-surface-muted truncate">
                        {act.subtitle}
                      </span>
                      <span className="font-mono text-[11px] text-on-surface-muted">
                        {formatDateTimeVN(act.timestamp_utc)}
                      </span>
                    </div>
                    <Badge tone={st.tone}>{st.label}</Badge>
                  </div>
                );
              })}
            </div>
          )}
        </Panel>
      </aside>
    </div>
  );
}
