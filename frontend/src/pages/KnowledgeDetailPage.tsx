import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import type {
  CreativeTechniqueItem,
  KnowledgeCategoryOption,
  ReferenceVideoListItem,
  StyleCollectionDetail,
  StyleCollectionListItem,
} from '../types/api';
import { formatDateTimeVN, formatMs } from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

const DNA_CARDS: Array<{
  key: keyof StyleCollectionDetail['dna_sections'];
  title: string;
  icon: string;
  iconColor: string;
}> = [
  { key: 'editing', title: 'Đặc trưng dựng phim', icon: 'content_cut', iconColor: 'text-primary' },
  { key: 'camera', title: 'Kỹ thuật quay & Camera', icon: 'videocam', iconColor: 'text-secondary' },
  { key: 'lighting', title: 'Đặc trưng ánh sáng', icon: 'wb_incandescent', iconColor: 'text-warning' },
  { key: 'color_grading', title: 'Chỉnh màu (Color Grading)', icon: 'palette', iconColor: 'text-secondary' },
  { key: 'audio', title: 'Đặc trưng âm thanh', icon: 'graphic_eq', iconColor: 'text-success' },
  { key: 'storytelling', title: 'Cấu trúc Storytelling', icon: 'auto_stories', iconColor: 'text-primary' },
];

export function KnowledgeDetailPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [allStyles, setAllStyles] = useState<StyleCollectionListItem[]>([]);
  const [categories, setCategories] = useState<KnowledgeCategoryOption[]>([]);
  const [allTechniques, setAllTechniques] = useState<CreativeTechniqueItem[]>([]);
  const [allRefs, setAllRefs] = useState<ReferenceVideoListItem[]>([]);
  const [detail, setDetail] = useState<StyleCollectionDetail | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Edit style panel
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({
    name: '',
    category: 'storytelling',
    summary: '',
    tags: '',
    user_notes: '',
    user_rating: 0,
  });
  const [savingEdit, setSavingEdit] = useState(false);

  // Attach technique / source pickers
  const [showAttachTech, setShowAttachTech] = useState(false);
  const [pickTechId, setPickTechId] = useState('');
  const [showAttachSource, setShowAttachSource] = useState(false);
  const [pickRefId, setPickRefId] = useState('');

  const loadStyle = async (styleId: string) => {
    setLoading(true);
    setError(null);
    try {
      const [d, techs, refs, cats] = await Promise.all([
        api.getStyle(styleId),
        api.listTechniques(),
        api.listReferences(),
        api.listKnowledgeCategories(),
      ]);
      setDetail(d);
      setAllTechniques(techs);
      setAllRefs(refs);
      setCategories(cats);
      setSearchParams({ styleId: d.id });
      setEditForm({
        name: d.name,
        category: d.category,
        summary: d.summary,
        tags: d.tags.join(', '),
        user_notes: d.user_notes,
        user_rating: d.user_rating,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải chi tiết bộ sưu tập kiến thức.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const list = await api.listStyles({ include_archived: true });
        setAllStyles(list);
        const paramId = searchParams.get('styleId');
        const target = paramId && list.some((s) => s.id === paramId) ? paramId : list[0]?.id;
        if (target) {
          await loadStyle(target);
        } else {
          setDetail(null);
          setLoading(false);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Không thể tải danh sách kiến thức.');
        setLoading(false);
      }
    };
    void init();
  }, []);

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setSavingEdit(true);
    setError(null);
    try {
      const updated = await api.updateStyle(detail.id, {
        name: editForm.name.trim(),
        category: editForm.category,
        summary: editForm.summary.trim(),
        tags: editForm.tags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        user_notes: editForm.user_notes.trim(),
        user_rating: editForm.user_rating,
      });
      setDetail(updated);
      setEditing(false);
      setNotice('Đã cập nhật chi tiết phong cách và đồng bộ chỉ mục FTS5.');
      const list = await api.listStyles({ include_archived: true });
      setAllStyles(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể cập nhật bộ sưu tập.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleAttachTechnique = async () => {
    if (!detail || !pickTechId) return;
    const updated = await api.attachTechniqueToStyle(detail.id, { technique_id: pickTechId });
    setDetail(updated);
    setShowAttachTech(false);
    setPickTechId('');
    setNotice('Đã thêm kỹ thuật vào bộ sưu tập phong cách.');
  };

  const handleDetachTechnique = async (techId: string) => {
    if (!detail) return;
    const updated = await api.detachTechniqueFromStyle(detail.id, techId);
    setDetail(updated);
  };

  const handleAttachSource = async () => {
    if (!detail || !pickRefId) return;
    const updated = await api.attachSourceToStyle(detail.id, { reference_video_id: pickRefId });
    setDetail(updated);
    setShowAttachSource(false);
    setPickRefId('');
    setNotice('Đã gắn thêm video tham khảo nguồn vào bộ sưu tập.');
  };

  const handleDetachSource = async (refId: string) => {
    if (!detail) return;
    const updated = await api.detachSourceFromStyle(detail.id, refId);
    setDetail(updated);
  };

  const handleDeleteStyle = async () => {
    if (!detail) return;
    if (!window.confirm(`Xóa bộ sưu tập "${detail.name}"? (Các kỹ thuật sáng tạo bên trong vẫn được giữ lại.)`)) {
      return;
    }
    await api.deleteStyle(detail.id);
    navigate('/creative-knowledge-base');
  };

  const handleCopyPrompt = async (id: string, textVal: string) => {
    try {
      await navigator.clipboard.writeText(textVal);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId(null), 2000);
    } catch {
      setNotice('Không thể truy cập clipboard trình duyệt.');
    }
  };

  if (loading) return <LoadingCard label="Đang tải chi tiết DNA phong cách..." />;
  if (error) return <ErrorBanner message={error} />;

  if (!detail) {
    return (
      <EmptyState
        icon="style"
        title="Chưa có bộ sưu tập phong cách nào để xem chi tiết"
        description="Hãy tạo bộ sưu tập trong Kho kiến thức sáng tạo hoặc lưu các bài học đã duyệt từ Báo cáo phân tích video (M2)."
        action={
          <Link
            to="/creative-knowledge-base"
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
          >
            <Icon name="psychology" className="text-[18px]" />
            <span>Mở Kho kiến thức sáng tạo</span>
          </Link>
        }
      />
    );
  }

  const attachedTechIds = new Set(detail.techniques.map((t) => t.id));
  const availableTechs = allTechniques.filter((t) => !attachedTechIds.has(t.id));
  const attachedRefIds = new Set(detail.sources.map((s) => s.reference_video_id));
  const availableRefs = allRefs.filter((r) => !attachedRefIds.has(r.id));

  return (
    <div className="flex flex-col gap-gutter-xl">
      {/* Page Header & Actions matching Stitch */}
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1.5 max-w-3xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="primary">{detail.category_label}</Badge>
            <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
              {detail.sources.length} video tham khảo · {detail.techniques.length} kỹ thuật · Cập nhật {formatDateTimeVN(detail.updated_at)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-headline text-headline-lg text-on-surface">{detail.name}</h1>
            {allStyles.length > 1 && (
              <select
                value={detail.id}
                onChange={(e) => void loadStyle(e.target.value)}
                aria-label="Chọn bộ sưu tập phong cách"
                className="h-9 px-3 rounded bg-panel border border-border font-body text-body-sm text-on-surface"
              >
                {allStyles.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            )}
          </div>
          {detail.summary && (
            <p className="font-body text-body-md text-on-surface-muted">{detail.summary}</p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setEditing((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md"
          >
            <Icon name="edit" className="text-[16px]" />
            <span>Chỉnh sửa</span>
          </button>
          <button
            type="button"
            onClick={() => setShowAttachTech((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-md"
          >
            <Icon name="add_circle" className="text-[16px]" />
            <span>Thêm kỹ thuật</span>
          </button>
          <button
            type="button"
            onClick={() => setShowAttachSource((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-md"
          >
            <Icon name="video_library" className="text-[16px]" />
            <span>Thêm video nguồn</span>
          </button>
          <Link
            to={`/create-from-learned-knowledge?styleId=${detail.id}`}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-lg"
          >
            <Icon name="auto_awesome" className="text-[18px]" />
            <span>Tạo nội dung theo phong cách này</span>
          </Link>
        </div>
      </section>

      {notice && (
        <div className="p-3 rounded-md bg-success-container/70 border border-success/40 flex items-center gap-2 text-on-success-container font-body text-body-sm">
          <Icon name="check_circle" className="text-success text-[18px]" />
          <span>{notice}</span>
        </div>
      )}

      {/* Inline Edit Panel */}
      {editing && (
        <Panel className="p-gutter-xl border-primary/70 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-surface">Chỉnh sửa bộ sưu tập phong cách</h2>
            <button type="button" onClick={handleDeleteStyle} className="font-label text-label-sm text-error hover:underline">
              Xóa bộ sưu tập
            </button>
          </div>
          <form onSubmit={handleSaveEdit} className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tên bộ sưu tập</span>
              <input
                type="text"
                required
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Danh mục</span>
              <select
                value={editForm.category}
                onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                {categories.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="md:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tóm tắt kiến thức đúc kết</span>
              <textarea
                rows={3}
                value={editForm.summary}
                onChange={(e) => setEditForm({ ...editForm, summary: e.target.value })}
                className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Thẻ (cách nhau dấu phẩy)</span>
              <input
                type="text"
                value={editForm.tags}
                onChange={(e) => setEditForm({ ...editForm, tags: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Ghi chú cá nhân</span>
              <input
                type="text"
                value={editForm.user_notes}
                onChange={(e) => setEditForm({ ...editForm, user_notes: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <div className="md:col-span-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(false)}
                className="px-3 py-1.5 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={savingEdit}
                className="px-4 py-1.5 rounded bg-primary text-on-primary font-label text-label-md"
              >
                {savingEdit ? 'Đang lưu...' : 'Lưu thay đổi'}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {/* Attach Technique / Video Drawers */}
      {showAttachTech && (
        <Panel className="p-4 border-secondary flex flex-wrap items-center gap-3">
          <select
            value={pickTechId}
            onChange={(e) => setPickTechId(e.target.value)}
            className="flex-1 min-w-[240px] h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
          >
            <option value="">-- Chọn kỹ thuật sáng tạo để gắn vào bộ sưu tập --</option>
            {availableTechs.map((t) => (
              <option key={t.id} value={t.id}>
                [{t.category_label}] {t.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!pickTechId}
            onClick={handleAttachTechnique}
            className="px-3.5 py-1.5 rounded bg-secondary text-on-secondary disabled:opacity-40 font-label text-label-sm"
          >
            Gắn kỹ thuật
          </button>
        </Panel>
      )}

      {showAttachSource && (
        <Panel className="p-4 border-secondary flex flex-wrap items-center gap-3">
          <select
            value={pickRefId}
            onChange={(e) => setPickRefId(e.target.value)}
            className="flex-1 min-w-[240px] h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
          >
            <option value="">-- Chọn video tham khảo nguồn để gắn --</option>
            {availableRefs.map((r) => (
              <option key={r.id} value={r.id}>
                [{r.platform}] {r.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!pickRefId}
            onClick={handleAttachSource}
            className="px-3.5 py-1.5 rounded bg-secondary text-on-secondary disabled:opacity-40 font-label text-label-sm"
          >
            Gắn video nguồn
          </button>
        </Panel>
      )}

      {/* Main 8 + 4 Grid matching Stitch */}
      <div className="grid grid-cols-12 gap-gutter-xl items-start">
        <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
          {/* Learning Summary */}
          <Panel className="p-gutter-xl flex flex-col gap-3">
            <h2 className="font-headline text-title-lg text-on-surface">Tóm tắt kiến thức đúc kết</h2>
            <p className="font-body text-body-md text-on-surface-muted">
              {detail.summary || 'Chưa có tóm tắt. Bấm "Chỉnh sửa" để bổ sung ghi chú tổng kết phong cách.'}
            </p>
            {detail.user_notes && (
              <p className="font-body text-body-sm text-secondary pt-2 border-t border-border">
                Ghi chú cá nhân: {detail.user_notes}
              </p>
            )}
          </Panel>

          {/* 6 DNA Cards matching Stitch */}
          <section className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
            {DNA_CARDS.map((card) => {
              const items = detail.dna_sections[card.key] ?? [];
              return (
                <Panel key={card.key} className="p-4 flex flex-col gap-2.5">
                  <div className="flex items-center gap-2">
                    <Icon name={card.icon} className={`${card.iconColor} text-[18px]`} />
                    <h3 className="font-title text-title-md text-on-surface">{card.title}</h3>
                  </div>
                  {items.length === 0 ? (
                    <p className="font-body text-body-sm text-on-surface-muted">
                      Chưa có kỹ thuật nào ghi nhận mục này.
                    </p>
                  ) : (
                    <ul className="list-disc pl-5 flex flex-col gap-1 font-body text-body-sm text-on-surface-muted">
                      {items.map((txt, i) => (
                        <li key={i}>{txt}</li>
                      ))}
                    </ul>
                  )}
                </Panel>
              );
            })}
          </section>

          {/* Linked Techniques List with Provenance */}
          <Panel className="p-gutter-xl flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-title-lg text-on-surface">
                Kỹ thuật sáng tạo thuộc bộ sưu tập ({detail.techniques.length})
              </h2>
              <Badge tone="neutral">Lưu trữ có cấu trúc · RAG</Badge>
            </div>
            {detail.techniques.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-muted">
                Chưa có kỹ thuật nào được gắn vào bộ sưu tập này.
              </p>
            ) : (
              <div className="flex flex-col gap-3">
                {detail.techniques.map((t) => (
                  <div
                    key={t.id}
                    className="p-3.5 rounded bg-sidebar border border-border flex flex-col gap-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-title text-title-md text-on-surface">{t.name}</span>
                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          <Badge tone="secondary">{t.category_label}</Badge>
                          {t.evidence_start_ms !== null && (
                            <span className="font-mono text-[11px] text-on-surface-muted">
                              Mốc {formatMs(t.evidence_start_ms)}
                              {t.evidence_end_ms !== null ? ` – ${formatMs(t.evidence_end_ms)}` : ''}
                            </span>
                          )}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDetachTechnique(t.id)}
                        className="font-label text-label-sm text-on-surface-muted hover:text-error"
                      >
                        Gỡ khỏi bộ
                      </button>
                    </div>
                    <p className="font-body text-body-sm text-on-surface-muted">{t.explanation}</p>
                    {t.when_to_use && (
                      <p className="font-body text-body-sm text-on-surface">
                        <strong className="text-success">Áp dụng:</strong> {t.when_to_use}
                      </p>
                    )}
                    {t.source_reference_video_id && (
                      <Link
                        to={`/video-analysis-report?refId=${t.source_reference_video_id}`}
                        className="font-mono text-[11px] text-secondary hover:underline"
                      >
                        Minh chứng: {t.source_video_title ?? 'Video tham khảo'} (Mở báo cáo gốc)
                      </Link>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {/* Example Scenes from Provenance Keyframes matching Stitch */}
          <Panel className="p-gutter-xl flex flex-col gap-4">
            <h2 className="font-headline text-title-lg text-on-surface">Cảnh quay ví dụ minh họa</h2>
            {detail.example_scenes.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-muted">
                Các kỹ thuật được lưu từ báo cáo phân tích video (M2) sẽ tự động đính kèm keyframe và mốc thời gian minh chứng tại đây.
              </p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {detail.example_scenes.map((sc) => (
                  <div
                    key={sc.technique_id}
                    className="rounded bg-sidebar border border-border overflow-hidden flex flex-col"
                  >
                    <div className="relative aspect-video bg-background border-b border-border flex items-center justify-center">
                      {sc.keyframe_url ? (
                        <img
                          src={sc.keyframe_url}
                          alt={sc.title}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <Icon name="movie" className="text-on-surface-muted text-[24px]" />
                      )}
                      {sc.start_ms !== null && (
                        <span className="absolute bottom-1.5 right-1.5 px-1.5 py-0.5 rounded bg-background/90 border border-border font-mono text-[11px] text-on-surface tabular-nums">
                          {formatMs(sc.start_ms)}
                        </span>
                      )}
                    </div>
                    <div className="p-2.5 flex flex-col gap-1">
                      <span className="font-label text-label-md text-on-surface line-clamp-1">
                        {sc.title}
                      </span>
                      <span className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                        {sc.summary}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>

        {/* Right Column (4 cols): Reusable Prompt Fragments + Source Videos */}
        <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
          <Panel className="p-gutter-xl flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-headline text-title-lg text-on-surface">Mẫu Prompt tái sử dụng</h2>
              <Badge tone="primary" mono>
                {detail.prompt_templates.length} mẫu
              </Badge>
            </div>

            {detail.prompt_templates.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-muted">
                Chưa có đoạn prompt mẫu nào. Bổ sung trường Prompt Fragment trong kỹ thuật sáng tạo để dùng lại nhanh.
              </p>
            ) : (
              <div className="flex flex-col gap-3">
                {detail.prompt_templates.map((pt) => (
                  <div
                    key={pt.technique_id}
                    className="p-3 rounded bg-sidebar border border-border flex flex-col gap-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-label text-label-sm text-on-surface-muted truncate">
                        {pt.title}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleCopyPrompt(pt.technique_id, pt.prompt_fragment)}
                        className="font-label text-label-sm text-primary hover:underline shrink-0"
                      >
                        {copiedId === pt.technique_id ? 'Đã chép' : 'Sao chép'}
                      </button>
                    </div>
                    <p className="font-mono text-mono-xs text-on-surface leading-relaxed">
                      {pt.prompt_fragment}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel className="p-gutter-xl flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-headline text-title-lg text-on-surface">Video tham khảo nguồn</h2>
              <span className="font-mono text-mono-xs text-on-surface-muted">
                {detail.sources.length} video
              </span>
            </div>

            {detail.sources.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-muted">
                Chưa gắn video tham khảo nguồn nào.
              </p>
            ) : (
              <div className="flex flex-col gap-2.5">
                {detail.sources.map((src) => (
                  <div
                    key={src.id}
                    className="flex items-center justify-between gap-2 p-2.5 rounded bg-sidebar border border-border"
                  >
                    <Link
                      to={`/video-analysis-report?refId=${src.reference_video_id}`}
                      className="flex items-center gap-2.5 min-w-0 flex-1 group"
                    >
                      <div className="w-16 h-10 rounded bg-background border border-border overflow-hidden shrink-0 flex items-center justify-center">
                        {src.thumbnail_url ? (
                          <img
                            src={src.thumbnail_url}
                            alt={src.title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <Icon name="movie" className="text-on-surface-muted text-[16px]" />
                        )}
                      </div>
                      <div className="flex flex-col min-w-0">
                        <span className="font-label text-label-md text-on-surface truncate group-hover:text-secondary">
                          {src.title}
                        </span>
                        <span className="font-mono text-[11px] text-on-surface-muted">
                          {src.platform} · {src.duration_ms ? formatMs(src.duration_ms) : 'URL'}
                        </span>
                      </div>
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleDetachSource(src.reference_video_id)}
                      title="Gỡ video nguồn"
                      className="text-on-surface-muted hover:text-error shrink-0"
                    >
                      <Icon name="close" className="text-[16px]" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </aside>
      </div>
    </div>
  );
}
