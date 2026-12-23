import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import type { ProjectDetail, ProjectListItem } from '../types/api';
import {
  CONTENT_MODE_LABELS,
  formatDateTimeVN,
  formatDuration,
  PLATFORM_LABELS,
  PROJECT_STATUS_LABELS,
} from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

export function ProjectsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<ProjectDetail | null>(null);
  const [filterType, setFilterType] = useState<string>('ALL');
  const [searchText, setSearchText] = useState<string>(searchParams.get('q') ?? '');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadProjects = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listProjects({
        project_type: filterType === 'ALL' ? undefined : filterType,
        q: searchText.trim() || undefined,
      });
      setProjects(list);
      if (list.length > 0 && (!selectedId || !list.some((p) => p.id === selectedId))) {
        setSelectedId(list[0].id);
      } else if (list.length === 0) {
        setSelectedId(null);
        setSelectedDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách dự án.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProjects();
  }, [filterType, searchText]);

  useEffect(() => {
    if (!selectedId) {
      setSelectedDetail(null);
      return;
    }
    let mounted = true;
    void api
      .getProject(selectedId)
      .then((d) => {
        if (mounted) setSelectedDetail(d);
      })
      .catch(() => {
        if (mounted) setSelectedDetail(null);
      });
    return () => {
      mounted = false;
    };
  }, [selectedId]);

  const handleDelete = async (id: string) => {
    if (!window.confirm('Bạn có chắc muốn xóa dự án này khỏi danh sách không?')) return;
    setDeleting(true);
    try {
      await api.deleteProject(id);
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể xóa dự án.');
    } finally {
      setDeleting(false);
    }
  };

  const approvedCount = projects.filter((p) => p.status === 'SCRIPT_APPROVED' || p.status === 'COMPLETED').length;

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left 8 cols */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Dự án</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Quản lý toàn bộ dự án video kiến thức và phim AI cục bộ, theo dõi tiến độ từng giai đoạn.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/knowledge-studio?new=1')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-lg"
          >
            <Icon name="add" className="text-[18px]" />
            <span>Tạo dự án mới</span>
          </button>
        </section>

        {/* Filter Bar */}
        <Panel className="p-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: 'ALL', label: `Tất cả (${projects.length})` },
              { id: 'KNOWLEDGE', label: 'Video kiến thức' },
              { id: 'AI_FILM', label: 'Phim AI' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilterType(tab.id)}
                className={`px-3 py-1.5 rounded-full font-label text-label-md border transition-colors duration-state-change ${
                  filterType === tab.id
                    ? 'bg-elevated text-on-surface border-primary'
                    : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="relative w-60">
            <Icon
              name="search"
              className="text-on-surface-muted text-[16px] absolute left-3 top-1/2 -translate-y-1/2"
            />
            <input
              type="search"
              value={searchText}
              onChange={(e) => {
                setSearchText(e.target.value);
                if (e.target.value) setSearchParams({ q: e.target.value });
                else setSearchParams({});
              }}
              placeholder="Lọc theo tiêu đề..."
              className="w-full h-9 pl-9 pr-3 rounded bg-background border border-border font-body text-body-sm text-on-surface focus:outline-none focus:border-primary"
            />
          </div>
        </Panel>

        {error && <ErrorBanner message={error} onRetry={loadProjects} />}

        {loading ? (
          <LoadingCard label="Đang tải danh sách dự án..." />
        ) : projects.length === 0 ? (
          <EmptyState
            icon="folder_open"
            title="Chưa có dự án nào"
            description="Tạo dự án video kiến thức mới để bắt đầu nhập chủ đề, tổng hợp nguồn tham khảo và biên soạn kịch bản bằng Gemini."
            action={
              <button
                type="button"
                onClick={() => navigate('/knowledge-studio?new=1')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="add" className="text-[18px]" />
                <span>Tạo dự án kiến thức</span>
              </button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
            {projects.map((proj) => {
              const st = PROJECT_STATUS_LABELS[proj.status] ?? { label: proj.status, tone: 'neutral' as const };
              const isSelected = proj.id === selectedId;
              return (
                <article
                  key={proj.id}
                  onClick={() => setSelectedId(proj.id)}
                  className={`cursor-pointer bg-panel rounded-md p-5 border flex flex-col justify-between gap-4 transition-colors duration-state-change ${
                    isSelected ? 'border-primary bg-elevated/40' : 'border-border hover:border-secondary/60'
                  }`}
                >
                  <div className="flex flex-col gap-2">
                    <div className="flex items-center justify-between gap-2">
                      <Badge tone={proj.project_type === 'AI_FILM' ? 'primary' : 'secondary'}>
                        {proj.project_type === 'AI_FILM' ? 'Phim AI' : 'Video kiến thức'}
                      </Badge>
                      <Badge tone={st.tone}>{st.label}</Badge>
                    </div>
                    <h2 className="font-headline text-title-lg text-on-surface">{proj.title}</h2>
                    {proj.topic && (
                      <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                        {proj.topic}
                      </p>
                    )}
                    <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-mono-xs text-on-surface-muted">
                      <span>{PLATFORM_LABELS[proj.platform] ?? proj.platform}</span>
                      <span>·</span>
                      <span>{proj.aspect_ratio}</span>
                      <span>·</span>
                      <span>{formatDuration(proj.target_duration_sec)}</span>
                      <span>·</span>
                      <span>{proj.sections_count} phân đoạn</span>
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-3 border-t border-border">
                    <span className="font-mono text-mono-xs text-on-surface-muted">
                      v{proj.script_versions_count} · {proj.word_count} từ
                    </span>
                    <span className="font-body text-body-sm text-on-surface-muted">
                      {formatDateTimeVN(proj.updated_at)}
                    </span>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>

      {/* Right 4 cols: Inspector Panel */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">Chi tiết dự án</h2>
            {selectedDetail && (
              <Badge tone={selectedDetail.project_type === 'AI_FILM' ? 'primary' : 'secondary'}>
                {selectedDetail.project_type === 'AI_FILM' ? 'Phim AI' : 'Kiến thức'}
              </Badge>
            )}
          </header>

          {!selectedDetail ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Chọn một dự án ở danh sách bên trái để xem thông tin chi tiết và mở Studio tương ứng.
            </p>
          ) : (
            <>
              <div className="flex flex-col gap-1">
                <h3 className="font-headline text-headline-md text-on-surface">
                  {selectedDetail.title}
                </h3>
                <p className="font-body text-body-sm text-on-surface-muted">
                  {selectedDetail.brief?.topic || selectedDetail.description || 'Chưa có mô tả chủ đề.'}
                </p>
              </div>

              <dl className="flex flex-col gap-2.5 pt-3 border-t border-border text-body-sm">
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-on-surface-muted">Trạng thái</dt>
                  <dd>
                    <Badge tone={(PROJECT_STATUS_LABELS[selectedDetail.status] ?? { tone: 'neutral' }).tone}>
                      {(PROJECT_STATUS_LABELS[selectedDetail.status] ?? { label: selectedDetail.status }).label}
                    </Badge>
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-on-surface-muted">Chế độ nội dung</dt>
                  <dd className="text-on-surface">
                    {selectedDetail.brief
                      ? CONTENT_MODE_LABELS[selectedDetail.brief.content_mode] ?? selectedDetail.brief.content_mode
                      : '—'}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-on-surface-muted">Phiên bản kịch bản</dt>
                  <dd className="font-mono text-mono-xs text-on-surface">
                    {selectedDetail.current_version_no ? `v${selectedDetail.current_version_no}` : 'Chưa tạo'}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-on-surface-muted">Tài liệu nguồn</dt>
                  <dd className="font-mono text-mono-xs text-on-surface">
                    {selectedDetail.sources.length} nguồn
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-on-surface-muted">Cập nhật lúc</dt>
                  <dd className="font-mono text-mono-xs text-on-surface-muted">
                    {formatDateTimeVN(selectedDetail.updated_at)}
                  </dd>
                </div>
              </dl>

              <div className="flex flex-col gap-2 pt-3 border-t border-border">
                <button
                  type="button"
                  onClick={() => navigate(`/knowledge-studio?projectId=${selectedDetail.id}`)}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
                >
                  <Icon name="menu_book" className="text-[18px]" />
                  <span>Mở Studio kiến thức</span>
                </button>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => handleDelete(selectedDetail.id)}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-elevated border border-border hover:border-error text-on-surface-muted hover:text-error font-label text-label-md transition-colors"
                >
                  <Icon name="delete" className="text-[16px]" />
                  <span>{deleting ? 'Đang xóa...' : 'Xóa dự án'}</span>
                </button>
              </div>
            </>
          )}
        </Panel>

        <Panel className="p-gutter-xl flex flex-col gap-3">
          <h2 className="font-headline text-title-lg text-on-panel">Thống kê dự án</h2>
          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded bg-elevated border border-border">
              <span className="font-body text-body-sm text-on-surface-muted block">Tổng dự án</span>
              <span className="font-mono text-[22px] font-semibold text-on-surface tabular-nums">
                {projects.length}
              </span>
            </div>
            <div className="p-3 rounded bg-elevated border border-border">
              <span className="font-body text-body-sm text-on-surface-muted block">Đã duyệt KB</span>
              <span className="font-mono text-[22px] font-semibold text-success tabular-nums">
                {approvedCount}
              </span>
            </div>
          </div>
        </Panel>
      </aside>
    </div>
  );
}
