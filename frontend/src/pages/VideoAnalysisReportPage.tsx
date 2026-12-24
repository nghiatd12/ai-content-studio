import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import type {
  KnowledgeCategoryOption,
  ReferenceVideoDetail,
  ReferenceVideoListItem,
  StyleCollectionListItem,
  VideoMdData,
} from '../types/api';
import {
  CONFIDENCE_LABELS,
  formatMs,
  INSIGHT_CATEGORY_LABELS,
} from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

type ReportTab =
  | 'overview'
  | 'script'
  | 'visual'
  | 'audio'
  | 'editing'
  | 'timeline'
  | 'insights';

const ROLE_COLORS: Record<string, string> = {
  HOOK: 'bg-primary',
  CONTEXT: 'bg-secondary',
  BODY: 'bg-success',
  B_ROLL: 'bg-[#63A4FF]',
  CLIMAX: 'bg-warning',
  CTA: 'bg-[#B388FF]',
  OTHER: 'bg-border',
};

export function VideoAnalysisReportPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const videoPlayerRef = useRef<HTMLVideoElement | null>(null);

  const [references, setReferences] = useState<ReferenceVideoListItem[]>([]);
  const [detail, setDetail] = useState<ReferenceVideoDetail | null>(null);
  const [activeTab, setActiveTab] = useState<ReportTab>('timeline');
  const [selectedInsights, setSelectedInsights] = useState<Set<string>>(new Set());

  const [loading, setLoading] = useState(true);
  const [savingInsights, setSavingInsights] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // M3 Save to Creative Knowledge Base drawer
  const [showSaveKbModal, setShowSaveKbModal] = useState(false);
  const [existingStyles, setExistingStyles] = useState<StyleCollectionListItem[]>([]);
  const [kbCategories, setKbCategories] = useState<KnowledgeCategoryOption[]>([]);
  const [kbTargetMode, setKbTargetMode] = useState<'new' | 'existing' | 'standalone'>('new');
  const [kbExistingStyleId, setKbExistingStyleId] = useState('');
  const [kbNewStyleName, setKbNewStyleName] = useState('');
  const [kbNewStyleCat, setKbNewStyleCat] = useState('documentary');
  const [savedStyleId, setSavedStyleId] = useState<string | null>(null);
  const [videoMd, setVideoMd] = useState<VideoMdData | null>(null);
  const [loadingVideoMd, setLoadingVideoMd] = useState(false);

  const loadRef = async (refId: string) => {
    setLoading(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const d = await api.getReference(refId);
      setDetail(d);
      setSearchParams({ refId: d.id });
      const initialSelected = new Set(
        (d.latest_analysis?.insights ?? [])
          .filter((i) => i.selected_for_kb)
          .map((i) => i.id),
      );
      setSelectedInsights(initialSelected);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải báo cáo phân tích.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const list = await api.listReferences();
        setReferences(list);
        const paramId = searchParams.get('refId');
        const analyzedFirst = list.find((r) => r.latest_analysis_id) ?? list[0];
        const target = paramId && list.some((r) => r.id === paramId) ? paramId : analyzedFirst?.id;
        if (target) {
          await loadRef(target);
        } else {
          setDetail(null);
          setLoading(false);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Không thể tải danh sách báo cáo.');
        setLoading(false);
      }
    };
    void init();
  }, []);

  const seekToMs = (ms: number) => {
    if (!videoPlayerRef.current) return;
    videoPlayerRef.current.currentTime = Math.max(0, ms / 1000);
    void videoPlayerRef.current.play().catch(() => {});
    videoPlayerRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  const toggleInsight = (id: string) => {
    setSelectedInsights((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const openSaveKbModal = async () => {
    if (!detail) return;
    if (selectedInsights.size === 0) {
      setActiveTab('insights');
      setError('Hãy đánh dấu chọn ít nhất 1 bài học sáng tạo trong tab "Bài học sáng tạo" trước khi lưu vào Kho kiến thức.');
      return;
    }
    setError(null);
    setKbNewStyleName(`Phong cách từ: ${detail.title}`);
    try {
      const [sList, cats] = await Promise.all([
        api.listStyles(),
        api.listKnowledgeCategories(),
      ]);
      setExistingStyles(sList);
      setKbCategories(cats);
      if (sList.length > 0) setKbExistingStyleId(sList[0].id);
    } catch {
      // Allow modal to open even if lists fail
    }
    setShowSaveKbModal(true);
  };

  const handleConfirmSaveToKb = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail || selectedInsights.size === 0) return;
    setSavingInsights(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await api.saveInsightsToKnowledge({
        reference_video_id: detail.id,
        insight_ids: Array.from(selectedInsights),
        collection_id: kbTargetMode === 'existing' ? kbExistingStyleId || null : null,
        new_collection_name: kbTargetMode === 'new' ? kbNewStyleName.trim() || null : null,
        new_collection_category: kbNewStyleCat,
      });
      setShowSaveKbModal(false);
      setSavedStyleId(res.style_collection?.id ?? null);
      setSuccessMsg(
        `Đã lưu ${res.saved_count} kỹ thuật sáng tạo có nguồn minh chứng vào Kho kiến thức sáng tạo (đã lập chỉ mục FTS5).`,
      );
      await loadRef(detail.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu bài học vào Kho kiến thức.');
    } finally {
      setSavingInsights(false);
    }
  };

  const handleExportJson = () => {
    if (!detail?.latest_analysis) return;
    const blob = new Blob([JSON.stringify(detail.latest_analysis, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `video-analysis-${detail.id.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) return <LoadingCard label="Đang tải báo cáo phân tích video..." />;
  if (error) return <ErrorBanner message={error} />;

  if (!detail || !detail.latest_analysis) {
    return (
      <EmptyState
        icon="bookmarks"
        title="Chưa có báo cáo phân tích video nào"
        description="Hãy vào Phòng lab phân tích video tham khảo để tải lên tệp video MP4/MOV/WebM và chạy phân tích bằng Gemini đa phương thức."
        action={
          <Link
            to="/video-reference-lab"
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
          >
            <Icon name="science" className="text-[18px]" />
            <span>Mở Phòng lab phân tích video</span>
          </Link>
        }
      />
    );
  }

  const analysis = detail.latest_analysis;
  const report = analysis.report_json;
  const dna = report.style_dna ?? {};
  const overallConf = CONFIDENCE_LABELS[analysis.overall_confidence_label] ?? {
    label: analysis.overall_confidence_label,
    tone: 'neutral' as const,
  };
  const totalDurationMs = Math.max(
    detail.duration_ms ?? 0,
    ...analysis.segments.map((s) => s.end_ms),
    1000,
  );

  return (
    <div className="flex flex-col gap-gutter-xl">
      {/* Page Header matching Stitch */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1.5 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="secondary">
              {detail.platform}
              {detail.width && detail.height ? ` · ${detail.width}×${detail.height}` : ''}
              {detail.fps ? ` · ${detail.fps}fps` : ''}
            </Badge>
            <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
              Thời lượng {formatMs(detail.duration_ms)} · {analysis.segments.length} phân đoạn · Model {analysis.model}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-headline text-headline-lg text-on-surface">
              Báo cáo: {detail.title}
            </h1>
            {references.length > 1 && (
              <select
                value={detail.id}
                onChange={(e) => void loadRef(e.target.value)}
                aria-label="Chọn báo cáo video tham khảo"
                className="h-9 px-3 rounded bg-panel border border-border font-body text-body-sm text-on-surface"
              >
                {references.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            disabled={loadingVideoMd}
            onClick={async () => {
              setLoadingVideoMd(true);
              setError(null);
              try {
                const res = await api.generateVideoMd(detail.id);
                setVideoMd(res);
                setSuccessMsg(`Đã tạo VIDEO.md gồm ${res.shot_count} cú máy (shot-by-shot).`);
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Không thể tạo VIDEO.md.');
              } finally {
                setLoadingVideoMd(false);
              }
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-lg"
          >
            <Icon name="description" className="text-[18px]" />
            <span>{loadingVideoMd ? 'Đang tạo VIDEO.md...' : 'Xuất VIDEO.md'}</span>
          </button>
          <button
            type="button"
            onClick={handleExportJson}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-lg"
          >
            <Icon name="download" className="text-[18px]" />
            <span>Xuất báo cáo JSON</span>
          </button>
          <button
            type="button"
            disabled={savingInsights}
            onClick={openSaveKbModal}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-lg"
          >
            <Icon name="bookmark_add" className="text-[18px]" />
            <span>
              {savingInsights
                ? 'Đang lưu...'
                : `Lưu vào kho kiến thức (${selectedInsights.size})`}
            </span>
          </button>
        </div>
      </section>

      {successMsg && (
        <div className="p-3.5 rounded-md bg-success-container/70 border border-success/40 flex flex-wrap items-center justify-between gap-2 text-on-success-container font-body text-body-md">
          <div className="flex items-center gap-2">
            <Icon name="check_circle" className="text-success text-[18px]" />
            <span>{successMsg}</span>
          </div>
          <Link
            to={savedStyleId ? `/knowledge-detail?styleId=${savedStyleId}` : '/creative-knowledge-base'}
            className="px-3 py-1 rounded bg-background/80 border border-success/40 font-label text-label-sm text-on-surface hover:border-primary"
          >
            Mở Kho kiến thức sáng tạo →
          </Link>
        </div>
      )}

      {videoMd && (
        <Panel className="p-5 border-secondary/50 flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-headline text-title-md text-on-surface">
                VIDEO.md — Phân rã Shot-by-Shot ({videoMd.shot_count} cú máy)
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">{videoMd.evidence_warning}</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void navigator.clipboard.writeText(videoMd.markdown_content)}
                className="px-3 py-1.5 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
              >
                Sao chép VIDEO.md
              </button>
              <button
                type="button"
                onClick={() => setVideoMd(null)}
                className="px-3 py-1.5 rounded bg-background border border-border font-label text-label-sm text-on-surface-muted"
              >
                Đóng
              </button>
            </div>
          </div>
          <pre className="p-3 rounded bg-background border border-border font-mono text-xs text-on-surface overflow-x-auto max-h-80 whitespace-pre-wrap">
            {videoMd.markdown_content}
          </pre>
        </Panel>
      )}

      {showSaveKbModal && (
        <Panel className="p-gutter-xl border-primary flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-surface">
              Lưu {selectedInsights.size} bài học đã duyệt vào Kho kiến thức sáng tạo (M3)
            </h2>
            <button type="button" onClick={() => setShowSaveKbModal(false)} className="text-on-surface-muted hover:text-on-surface">
              <Icon name="close" />
            </button>
          </div>
          <form onSubmit={handleConfirmSaveToKb} className="flex flex-col gap-3">
            <div className="flex flex-wrap gap-2">
              {[
                ['new', 'Tạo Bộ sưu tập phong cách mới'],
                ['existing', 'Thêm vào Bộ sưu tập đã có'],
                ['standalone', 'Chỉ lưu danh sách Kỹ thuật'],
              ].map(([mode, label]) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setKbTargetMode(mode as 'new' | 'existing' | 'standalone')}
                  className={`px-3 py-1.5 rounded border font-label text-label-sm ${
                    kbTargetMode === mode
                      ? 'bg-elevated text-on-surface border-primary'
                      : 'bg-background text-on-surface-muted border-border'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {kbTargetMode === 'new' && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <input
                  type="text"
                  required
                  value={kbNewStyleName}
                  onChange={(e) => setKbNewStyleName(e.target.value)}
                  placeholder="Tên bộ sưu tập phong cách..."
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                />
                <select
                  value={kbNewStyleCat}
                  onChange={(e) => setKbNewStyleCat(e.target.value)}
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                >
                  {kbCategories.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {kbTargetMode === 'existing' && (
              <select
                value={kbExistingStyleId}
                onChange={(e) => setKbExistingStyleId(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                {existingStyles.length === 0 ? (
                  <option value="">Chưa có bộ sưu tập nào — hãy chọn Tạo mới</option>
                ) : (
                  existingStyles.map((s) => (
                    <option key={s.id} value={s.id}>
                      [{s.category_label}] {s.name}
                    </option>
                  ))
                )}
              </select>
            )}

            <p className="font-body text-body-sm text-on-surface-muted">
              Mỗi bài học được chọn sẽ trở thành một <strong>CreativeTechnique</strong> kèm nguồn video, mốc thời gian, keyframe và mã phân tích gốc. Không tự động lưu các bài học chưa được đánh dấu.
            </p>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowSaveKbModal(false)}
                className="px-3.5 py-1.5 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={savingInsights || (kbTargetMode === 'existing' && !kbExistingStyleId)}
                className="px-4 py-1.5 rounded bg-primary text-on-primary disabled:opacity-40 font-label text-label-md"
              >
                {savingInsights ? 'Đang lưu...' : 'Xác nhận lưu vào Kho kiến thức'}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {/* Report Navigation Tabs matching Stitch */}
      <Panel className="p-3 flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" className="flex flex-wrap items-center gap-1">
          {(
            [
              ['overview', 'Tổng quan'],
              ['script', 'Kịch bản & Transcript'],
              ['visual', 'Phân tích hình ảnh'],
              ['audio', 'Phân tích âm thanh'],
              ['editing', 'Phân tích dựng phim'],
              ['timeline', 'Timeline'],
              ['insights', `Bài học sáng tạo (${analysis.insights.length})`],
            ] as Array<[ReportTab, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeTab === id}
              onClick={() => setActiveTab(id)}
              className={`px-3 py-1.5 rounded font-label text-label-md transition-colors ${
                activeTab === id
                  ? 'bg-elevated text-on-elevated border border-border'
                  : 'text-on-surface-muted hover:bg-elevated/50 hover:text-on-surface'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={overallConf.tone}>Độ tin cậy: {overallConf.label}</Badge>
          {report.timestamp_tolerance_ms && (
            <span className="font-mono text-mono-xs text-on-surface-muted">
              Sai số mốc ±{(report.timestamp_tolerance_ms / 1000).toFixed(1)}s
            </span>
          )}
        </div>
      </Panel>

      {/* Main 8 + 4 Grid matching Stitch */}
      <div className="grid grid-cols-12 gap-gutter-xl items-start">
        <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
          {/* Interactive Video Preview Player */}
          {detail.media_url && (
            <Panel className="p-4 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-muted">
                  Trình phát đối chiếu mốc thời gian (bấm "Kiểm tra cảnh" ở Timeline để tua nhanh)
                </span>
                <span className="font-mono text-mono-xs text-secondary">
                  {detail.video_codec ?? 'video'} · {detail.has_audio ? detail.audio_codec ?? 'audio' : 'không audio'}
                </span>
              </div>
              <video
                ref={videoPlayerRef}
                src={detail.media_url}
                poster={detail.thumbnail_url ?? undefined}
                controls
                className="w-full max-h-[360px] rounded border border-border bg-black"
              />
            </Panel>
          )}

          {/* TAB: TIMELINE */}
          {activeTab === 'timeline' && (
            <Panel className="p-gutter-xl flex flex-col gap-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-headline text-title-lg text-on-surface">
                  Phân tích dòng thời gian (Timeline)
                </h2>
                <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
                  {analysis.segments.length} phân đoạn · {detail.keyframes.length} keyframe FFmpeg
                </span>
              </div>

              {/* Proportional Visual Timeline Strip */}
              <div className="p-3 rounded bg-sidebar border border-border flex flex-col gap-2">
                <div className="flex items-center justify-between font-mono text-mono-xs text-on-surface-muted tabular-nums">
                  <span>00:00</span>
                  <span>{formatMs(Math.floor(totalDurationMs / 2))}</span>
                  <span>{formatMs(totalDurationMs)}</span>
                </div>
                <div className="w-full h-3 rounded bg-elevated overflow-hidden flex gap-0.5">
                  {analysis.segments.map((seg) => {
                    const span = Math.max(seg.end_ms - seg.start_ms, 500);
                    const pct = Math.max(4, (span / totalDurationMs) * 100);
                    return (
                      <button
                        key={seg.id}
                        type="button"
                        onClick={() => seekToMs(seg.start_ms)}
                        title={`${seg.title} (${formatMs(seg.start_ms)} – ${formatMs(seg.end_ms)})`}
                        className={`h-full ${ROLE_COLORS[seg.segment_role] ?? 'bg-secondary'} hover:opacity-80`}
                        style={{ width: `${pct}%` }}
                      />
                    );
                  })}
                </div>
              </div>

              {/* Segment Cards matching Stitch */}
              <div className="flex flex-col gap-4">
                {analysis.segments.map((seg, idx) => {
                  const conf = CONFIDENCE_LABELS[seg.confidence] ?? {
                    label: seg.confidence,
                    tone: 'neutral' as const,
                  };
                  return (
                    <article
                      key={seg.id}
                      className="p-4 rounded-md bg-sidebar border border-border grid grid-cols-1 md:grid-cols-12 gap-4"
                    >
                      <div className="md:col-span-4 flex flex-col gap-2">
                        <div className="relative rounded overflow-hidden border border-border aspect-video bg-background flex items-center justify-center">
                          {seg.keyframe_url ? (
                            <img
                              src={seg.keyframe_url}
                              alt={`Keyframe ${seg.title}`}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <Icon name="image_not_supported" className="text-on-surface-muted text-[24px]" />
                          )}
                          <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-[11px] text-on-surface tabular-nums">
                            Cảnh {String(idx + 1).padStart(2, '0')} · {formatMs(seg.start_ms)} – {formatMs(seg.end_ms)}
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge tone="primary">{seg.segment_role}</Badge>
                          <Badge tone={conf.tone}>{conf.label}</Badge>
                        </div>
                      </div>

                      <div className="md:col-span-8 flex flex-col gap-2.5">
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="font-title text-title-md text-on-surface">{seg.title}</h3>
                          {detail.media_url && (
                            <button
                              type="button"
                              onClick={() => seekToMs(seg.start_ms)}
                              className="px-2.5 py-1 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-sm shrink-0"
                            >
                              Kiểm tra cảnh
                            </button>
                          )}
                        </div>

                        {seg.transcript_excerpt && (
                          <p className="font-body text-body-sm text-on-surface-muted">
                            <strong className="text-on-surface">Lời dẫn:</strong> “{seg.transcript_excerpt}”
                          </p>
                        )}
                        <p className="font-body text-body-sm text-on-surface-muted">
                          <strong className="text-on-surface">Mô tả hình ảnh:</strong> {seg.visual_summary}
                        </p>

                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
                          <div className="p-2 rounded bg-panel border border-border">
                            <span className="block font-label text-[11px] text-on-surface-muted">Góc máy</span>
                            <span className="font-body text-body-sm text-on-surface">{seg.camera_angle || '—'}</span>
                          </div>
                          <div className="p-2 rounded bg-panel border border-border">
                            <span className="block font-label text-[11px] text-on-surface-muted">Chuyển động</span>
                            <span className="font-body text-body-sm text-on-surface">{seg.camera_movement || '—'}</span>
                          </div>
                          <div className="p-2 rounded bg-panel border border-border">
                            <span className="block font-label text-[11px] text-on-surface-muted">Kỹ thuật dựng</span>
                            <span className="font-body text-body-sm text-on-surface">{seg.editing_technique || '—'}</span>
                          </div>
                        </div>

                        {seg.audio_notes && (
                          <p className="font-body text-body-sm text-on-surface-muted">
                            <strong className="text-on-surface">Âm thanh:</strong> {seg.audio_notes}
                          </p>
                        )}

                        <div className="p-2.5 rounded bg-elevated border border-border">
                          <span className="font-label text-label-sm text-on-primary-container">
                            Bài học sáng tạo:{' '}
                          </span>
                          <span className="font-body text-body-sm text-on-elevated">
                            {seg.creative_lesson}
                          </span>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            </Panel>
          )}

          {/* TAB: OVERVIEW */}
          {activeTab === 'overview' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <h2 className="font-headline text-title-lg text-on-surface">Tổng quan phân tích</h2>
              <div className="flex flex-col gap-3 font-body text-body-md text-on-surface">
                <div className="p-4 rounded bg-sidebar border border-border">
                  <span className="font-label text-label-sm uppercase text-secondary block mb-1">Tổng quan</span>
                  <p>{report.overview || '—'}</p>
                </div>
                <div className="p-4 rounded bg-sidebar border border-border">
                  <span className="font-label text-label-sm uppercase text-primary block mb-1">Phân tích Hook mở đầu</span>
                  <p>{report.hook_analysis || '—'}</p>
                </div>
                <div className="p-4 rounded bg-sidebar border border-border">
                  <span className="font-label text-label-sm uppercase text-secondary block mb-1">Cấu trúc kể chuyện (Storytelling)</span>
                  <p>{report.story_structure || '—'}</p>
                </div>
                <div className="p-4 rounded bg-sidebar border border-border">
                  <span className="font-label text-label-sm uppercase text-success block mb-1">Kết thúc &amp; CTA</span>
                  <p>{report.cta_analysis || '—'}</p>
                </div>
              </div>
            </Panel>
          )}

          {/* TAB: SCRIPT & TRANSCRIPT */}
          {activeTab === 'script' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex items-center justify-between">
                <h2 className="font-headline text-title-lg text-on-surface">Transcript &amp; Lời thoại theo mốc thời gian</h2>
                <Badge tone="neutral">
                  {detail.transcript ? `${detail.transcript.provider} · ${detail.transcript.status}` : 'Chưa có transcript'}
                </Badge>
              </div>
              {!detail.transcript || detail.transcript.segments.length === 0 ? (
                <p className="font-body text-body-md text-on-surface-muted">
                  Video này không có lời thoại rõ ràng hoặc chưa có transcript chi tiết.
                </p>
              ) : (
                <div className="flex flex-col gap-2">
                  {detail.transcript.segments.map((seg) => (
                    <div
                      key={seg.id}
                      onClick={() => seekToMs(seg.start_ms)}
                      className="cursor-pointer p-3 rounded bg-sidebar border border-border hover:border-secondary flex items-start gap-3"
                    >
                      <span className="font-mono text-mono-xs text-secondary shrink-0 tabular-nums">
                        {formatMs(seg.start_ms)} – {formatMs(seg.end_ms)}
                      </span>
                      <div className="flex flex-col gap-0.5">
                        {seg.speaker && (
                          <span className="font-label text-label-sm text-primary">{seg.speaker}</span>
                        )}
                        <span className="font-body text-body-md text-on-surface">{seg.text}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          )}

          {/* TAB: VISUAL */}
          {activeTab === 'visual' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <h2 className="font-headline text-title-lg text-on-surface">Phân tích hình ảnh, ánh sáng &amp; máy quay</h2>
              <div className="p-4 rounded bg-sidebar border border-border">
                <span className="font-label text-label-sm uppercase text-secondary block mb-1">Hình ảnh, ánh sáng &amp; màu sắc</span>
                <p className="font-body text-body-md text-on-surface">{report.visual_style_analysis || '—'}</p>
              </div>
              <div className="p-4 rounded bg-sidebar border border-border">
                <span className="font-label text-label-sm uppercase text-primary block mb-1">Góc máy &amp; chuyển động camera</span>
                <p className="font-body text-body-md text-on-surface">{report.camera_analysis || '—'}</p>
              </div>
              <div className="p-4 rounded bg-sidebar border border-border">
                <span className="font-label text-label-sm uppercase text-on-surface-muted block mb-1">Phụ đề &amp; chữ trên màn hình</span>
                <p className="font-body text-body-md text-on-surface">{report.subtitles_analysis || '—'}</p>
              </div>
            </Panel>
          )}

          {/* TAB: AUDIO */}
          {activeTab === 'audio' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <h2 className="font-headline text-title-lg text-on-surface">Phân tích âm thanh</h2>
              {detail.audio_url && (
                <audio controls src={detail.audio_url} className="w-full" />
              )}
              <div className="p-4 rounded bg-sidebar border border-border">
                <p className="font-body text-body-md text-on-surface">{report.audio_analysis || '—'}</p>
              </div>
            </Panel>
          )}

          {/* TAB: EDITING */}
          {activeTab === 'editing' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <h2 className="font-headline text-title-lg text-on-surface">Phân tích dựng phim &amp; nhịp cắt</h2>
              <div className="p-4 rounded bg-sidebar border border-border">
                <p className="font-body text-body-md text-on-surface">{report.editing_rhythm_analysis || '—'}</p>
              </div>
            </Panel>
          )}

          {/* TAB: INSIGHTS REVIEW & SELECTION */}
          {activeTab === 'insights' && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-title-lg text-on-surface">
                    Chọn lọc bài học sáng tạo để lưu vào Kho kiến thức
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-muted">
                    Chỉ những bài học bạn đánh dấu xác nhận mới được lưu và chuyển sang Kho kiến thức sáng tạo (M3).
                  </p>
                </div>
                <button
                  type="button"
                  disabled={savingInsights}
                  onClick={openSaveKbModal}
                  className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Lưu vào kho kiến thức ({selectedInsights.size}/{analysis.insights.length})
                </button>
              </div>

              <div className="flex flex-col gap-3">
                {analysis.insights.map((ins) => {
                  const checked = selectedInsights.has(ins.id);
                  const conf = CONFIDENCE_LABELS[ins.insight_type] ?? {
                    label: ins.insight_type,
                    tone: 'neutral' as const,
                  };
                  return (
                    <label
                      key={ins.id}
                      className={`cursor-pointer p-4 rounded-md border flex items-start gap-3 transition-colors ${
                        checked
                          ? 'bg-elevated border-primary'
                          : 'bg-sidebar border-border hover:border-secondary/60'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleInsight(ins.id)}
                        className="mt-1 h-4 w-4 rounded accent-[#8B7CFF]"
                      />
                      <div className="flex-1 flex flex-col gap-1.5 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-title text-title-md text-on-surface">{ins.title}</span>
                          <Badge tone="secondary">
                            {INSIGHT_CATEGORY_LABELS[ins.category] ?? ins.category}
                          </Badge>
                          <Badge tone={conf.tone}>{conf.label}</Badge>
                          {ins.start_ms !== null && (
                            <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
                              {formatMs(ins.start_ms)}
                              {ins.end_ms !== null ? ` – ${formatMs(ins.end_ms)}` : ''}
                            </span>
                          )}
                        </div>
                        <p className="font-body text-body-sm text-on-surface-muted">
                          <strong className="text-on-surface">Quan sát:</strong> {ins.finding}
                        </p>
                        <p className="font-body text-body-sm text-on-surface">
                          <strong className="text-primary">Cách áp dụng:</strong> {ins.lesson}
                        </p>
                        {ins.prompt_fragment && (
                          <code className="block p-2 rounded bg-background border border-border font-mono text-mono-xs text-secondary">
                            Prompt gợi ý: {ins.prompt_fragment}
                          </code>
                        )}
                      </div>
                    </label>
                  );
                })}
              </div>
            </Panel>
          )}
        </div>

        {/* Right 4 cols: Strengths/Weaknesses/Uncertainty + Style DNA matching Stitch */}
        <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
          <Panel className="p-gutter-xl flex flex-col gap-4">
            <div className="flex items-center gap-2">
              <Icon name="lightbulb" className="text-primary text-[20px]" />
              <h2 className="font-headline text-title-lg text-on-surface">Bài học sáng tạo cốt lõi</h2>
            </div>

            {report.strengths && report.strengths.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <span className="font-label text-label-md text-success">Điểm mạnh nổi bật</span>
                <ul className="list-disc pl-5 flex flex-col gap-1 font-body text-body-sm text-on-surface-muted">
                  {report.strengths.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {report.weaknesses && report.weaknesses.length > 0 && (
              <div className="flex flex-col gap-1.5 pt-3 border-t border-border">
                <span className="font-label text-label-md text-warning">Điểm yếu cần tránh</span>
                <ul className="list-disc pl-5 flex flex-col gap-1 font-body text-body-sm text-on-surface-muted">
                  {report.weaknesses.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {report.uncertainty_notes && report.uncertainty_notes.length > 0 && (
              <div className="flex flex-col gap-1.5 pt-3 border-t border-border">
                <span className="font-label text-label-md text-secondary">
                  Giới hạn &amp; điểm không suy đoán
                </span>
                <ul className="list-disc pl-5 flex flex-col gap-1 font-body text-body-sm text-on-surface-muted">
                  {report.uncertainty_notes.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </Panel>

          <Panel className="p-gutter-xl flex flex-col gap-3">
            <h2 className="font-headline text-title-lg text-on-surface">DNA Phong cách</h2>
            {[
              ['Hook hiệu quả', dna.effective_hook],
              ['Kỹ thuật storytelling', dna.storytelling_pattern],
              ['Phong cách hình ảnh', dna.visual_style],
              ['Phong cách dựng phim', dna.editing_style],
              ['Đặc trưng âm thanh', dna.audio_signature],
            ].map(([label, val]) => (
              <div key={String(label)} className="p-3 rounded bg-sidebar border border-border flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">{label}</span>
                <span className="font-body text-body-sm text-on-surface">{val || '—'}</span>
              </div>
            ))}
            {dna.key_techniques && dna.key_techniques.length > 0 && (
              <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1.5">
                <span className="font-label text-label-sm text-on-primary-container">
                  Những kỹ thuật đáng học hỏi
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {dna.key_techniques.map((t) => (
                    <Badge key={t} tone="primary">
                      {t}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </Panel>
        </aside>
      </div>
    </div>
  );
}
