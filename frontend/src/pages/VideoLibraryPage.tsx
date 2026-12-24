import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import {
  Badge,
  EmptyState,
  ErrorBanner,
  Icon,
  LoadingCard,
  Panel,
} from '../components/ui/Primitives';
import type { RenderOutputItem } from '../types/api';
import { formatBytes, formatDateTimeVN } from '../utils/format';

function formatMs(ms: number | null): string {
  if (!ms || ms <= 0) return '00:00';
  const totalSec = Math.floor(ms / 1000);
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

type VideoFilter = 'ALL' | 'KNOWLEDGE' | 'AI_FILM' | 'VERTICAL' | 'HORIZONTAL';

export function VideoLibraryPage() {
  const [renders, setRenders] = useState<RenderOutputItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<VideoFilter>('ALL');
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [showLog, setShowLog] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listRenders();
      setRenders(list);
      setSelectedId((prev) => (prev && list.some((r) => r.id === prev) ? prev : list[0]?.id ?? null));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách video đã xuất.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const filtered = useMemo(() => {
    return renders.filter((r) => {
      if (filter === 'KNOWLEDGE') return r.project_type === 'KNOWLEDGE';
      if (filter === 'AI_FILM') return r.project_type === 'AI_FILM';
      if (filter === 'VERTICAL') return r.aspect_ratio === '9:16';
      if (filter === 'HORIZONTAL') return r.aspect_ratio === '16:9';
      return true;
    });
  }, [renders, filter]);

  const featured = useMemo(() => {
    return renders.find((r) => r.id === selectedId) ?? filtered[0] ?? renders[0] ?? null;
  }, [renders, selectedId, filtered]);

  const handleDelete = async (id: string) => {
    setDeleting(true);
    setError(null);
    try {
      await api.deleteRender(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể xóa bản xuất video.');
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingCard label="Đang tải Thư viện video..." />;

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left 8 Columns: Featured Player & Collection */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Thư viện video</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Xem lại, kiểm tra thông số kỹ thuật thực tế từ FFprobe và tải về các video MP4 đã dựng cục bộ.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={load}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
            >
              <Icon name="refresh" className="text-[17px]" />
              <span>Làm mới</span>
            </button>
            <Link
              to="/generation-center?tab=remotion_studio"
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90"
            >
              <Icon name="animation" className="text-[18px]" />
              <span>Remotion Studio (M10)</span>
            </Link>
            <Link
              to="/generation-center?tab=audio_render"
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
            >
              <Icon name="movie_creation" className="text-[18px]" />
              <span>Xuất video mới (FFmpeg)</span>
            </Link>
          </div>
        </section>

        {error && <ErrorBanner message={error} onRetry={load} />}

        {renders.length === 0 ? (
          <EmptyState
            icon="video_library"
            title="Chưa có video nào được render hoàn chỉnh"
            description="Hãy mở Trung tâm tạo nội dung → tab Âm thanh, Phụ đề & Render để ghép phân cảnh, giọng đọc tiếng Việt, nhạc nền và xuất tệp MP4 bằng FFmpeg cục bộ."
            action={
              <Link
                to="/generation-center?tab=audio_render"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
              >
                <Icon name="bolt" className="text-[18px]" />
                <span>Mở Trình Render FFmpeg (M7)</span>
              </Link>
            }
          />
        ) : (
          <>
            {/* Featured Video Player */}
            {featured && (
              <Panel className="p-gutter-xl flex flex-col gap-4">
                <header className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-headline text-title-lg text-on-panel">{featured.title}</h2>
                      <Badge tone={featured.status === 'SUCCEEDED' ? 'success' : 'error'}>
                        {featured.status === 'SUCCEEDED' ? 'Hoàn thành' : 'Lỗi render'}
                      </Badge>
                      <Badge tone={featured.render_engine === 'REMOTION' ? 'secondary' : 'neutral'}>
                        {featured.render_engine === 'REMOTION' ? 'Remotion M10' : 'FFmpeg M7'}
                      </Badge>
                      {featured.upscaled && <Badge tone="warning">Có Upscale</Badge>}
                    </div>
                    <span className="font-mono text-mono-xs text-on-surface-muted">
                      {featured.project_title ?? 'Dự án'} · {formatMs(featured.duration_ms)} ·{' '}
                      {featured.target_width}×{featured.target_height} · {Math.round(featured.fps)}fps ·{' '}
                      {formatDateTimeVN(featured.created_at)}
                    </span>
                  </div>

                  {featured.video_url && (
                    <a
                      href={featured.video_url}
                      download={`${featured.title.replace(/[^a-zA-Z0-9_-]/g, '_')}.mp4`}
                      className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90"
                    >
                      <Icon name="download" className="text-[17px]" />
                      <span>Tải MP4</span>
                    </a>
                  )}
                </header>

                <div className="relative aspect-video rounded bg-background border border-border overflow-hidden flex items-center justify-center">
                  {featured.video_url ? (
                    <video
                      key={featured.id}
                      src={featured.video_url}
                      poster={featured.thumbnail_url ?? undefined}
                      controls
                      className="w-full h-full object-contain bg-black"
                    />
                  ) : (
                    <span className="font-body text-body-sm text-on-surface-muted">
                      Không tìm thấy tệp video cục bộ.
                    </span>
                  )}
                </div>
              </Panel>
            )}

            {/* Filter Bar & Video Collection Grid */}
            <section className="flex flex-col gap-gutter-lg">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {(
                    [
                      ['ALL', `Tất cả (${renders.length})`],
                      ['KNOWLEDGE', `Video kiến thức (${renders.filter((r) => r.project_type === 'KNOWLEDGE').length})`],
                      ['AI_FILM', `Phim AI (${renders.filter((r) => r.project_type === 'AI_FILM').length})`],
                      ['HORIZONTAL', '16:9 Ngang'],
                      ['VERTICAL', '9:16 Dọc'],
                    ] as const
                  ).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setFilter(key)}
                      className={`px-3 py-1.5 rounded border font-label text-label-sm transition-colors ${
                        filter === key
                          ? 'bg-elevated text-on-elevated border-primary'
                          : 'bg-panel text-on-surface-muted border-border hover:text-on-surface'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <span className="font-mono text-mono-xs text-on-surface-muted">
                  Sắp xếp: Mới nhất
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
                {filtered.map((item) => {
                  const active = item.id === featured?.id;
                  return (
                    <article
                      key={item.id}
                      onClick={() => setSelectedId(item.id)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') setSelectedId(item.id);
                      }}
                      className={`bg-panel rounded-md overflow-hidden flex flex-col cursor-pointer transition-colors ${
                        active
                          ? 'border-2 border-primary'
                          : 'border border-border hover:border-primary/60'
                      }`}
                    >
                      <div className="relative aspect-video bg-background overflow-hidden">
                        {item.thumbnail_url ? (
                          <img
                            src={item.thumbnail_url}
                            alt={item.title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center text-on-surface-muted">
                            <Icon name="movie" className="text-[36px] opacity-50" />
                          </div>
                        )}
                        <div className="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-on-surface">
                          {formatMs(item.duration_ms)}
                        </div>
                        {item.upscaled && (
                          <div className="absolute top-2 left-2">
                            <Badge tone="warning">Upscaled</Badge>
                          </div>
                        )}
                      </div>
                      <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                        <div className="flex flex-col gap-1">
                          <h3 className="font-title text-title-md text-on-panel line-clamp-1">
                            {item.title}
                          </h3>
                          <span className="font-body text-body-sm text-on-surface-muted">
                            {item.aspect_ratio} · {item.target_width}×{item.target_height} ·{' '}
                            {Math.round(item.fps)}fps
                          </span>
                        </div>
                        <div className="flex items-center justify-between pt-2 border-t border-border">
                          <span className="font-mono text-mono-xs text-on-surface-muted">
                            {formatBytes(item.size_bytes)}
                          </span>
                          <Badge tone={item.status === 'SUCCEEDED' ? 'success' : 'error'}>
                            {item.status === 'SUCCEEDED' ? 'Hoàn thành' : 'Thất bại'}
                          </Badge>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>
          </>
        )}
      </div>

      {/* Right 4 Columns: Technical Specs & FFmpeg Log Inspector */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl xl:sticky xl:top-[72px]">
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Thông số kỹ thuật</h2>
            <span className="font-mono text-mono-xs text-secondary">
              {featured?.video_codec?.toUpperCase() ?? 'MP4'} · {featured?.audio_codec?.toUpperCase() ?? 'AAC'}
            </span>
          </header>

          {!featured ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Chọn một video đã render để xem đầy đủ thông số kỹ thuật thực tế đo từ FFprobe.
            </p>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
                  <span className="font-body text-body-sm text-on-surface-muted">Độ phân giải xuất</span>
                  <span className="font-mono text-mono-sm text-on-elevated">
                    {featured.target_width} × {featured.target_height}
                  </span>
                </div>
                <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
                  <span className="font-body text-body-sm text-on-surface-muted">Nguồn gốc lớn nhất</span>
                  <span className="font-mono text-mono-sm text-on-elevated">
                    {featured.source_max_resolution ?? 'Tự động'}
                  </span>
                </div>
                <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
                  <span className="font-body text-body-sm text-on-surface-muted">Thời lượng</span>
                  <span className="font-mono text-mono-sm text-on-elevated">
                    {formatMs(featured.duration_ms)}
                  </span>
                </div>
                <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
                  <span className="font-body text-body-sm text-on-surface-muted">Dung lượng tệp</span>
                  <span className="font-mono text-mono-sm text-on-elevated">
                    {formatBytes(featured.size_bytes)}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5">
                <Badge tone={featured.has_audio ? 'success' : 'warning'}>
                  {featured.has_audio ? 'Có âm thanh' : 'Không âm thanh'}
                </Badge>
                <Badge tone={featured.audio_ducking ? 'secondary' : 'neutral'}>
                  Ducking: {featured.audio_ducking ? 'Bật' : 'Tắt'}
                </Badge>
                <Badge tone={featured.burn_subtitles ? 'primary' : 'neutral'}>
                  Phụ đề: {featured.burn_subtitles ? 'Gắn cứng (Burn-in)' : 'Track mềm / Không'}
                </Badge>
                {featured.upscaled && (
                  <Badge tone="warning">Đã phóng to từ nguồn độ phân giải thấp hơn</Badge>
                )}
              </div>

              <div className="flex items-center justify-between gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setShowLog((v) => !v)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                >
                  <Icon name="terminal" className="text-[15px]" />
                  <span>{showLog ? 'Ẩn log FFmpeg' : 'Xem log FFmpeg'}</span>
                </button>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => handleDelete(featured.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-[#3A1412] border border-error/40 text-[#FF9B95] font-label text-label-sm"
                >
                  <Icon name="delete" className="text-[15px]" />
                  <span>Xóa bản xuất</span>
                </button>
              </div>

              {showLog && (
                <pre className="p-3 rounded bg-background border border-border font-mono text-[11px] text-on-surface-muted max-h-64 overflow-auto whitespace-pre-wrap break-all">
                  {featured.ffmpeg_log || 'Không có nhật ký FFmpeg.'}
                </pre>
              )}
            </>
          )}
        </Panel>
      </aside>
    </div>
  );
}
