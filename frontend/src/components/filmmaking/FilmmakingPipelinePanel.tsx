import { useEffect, useState } from 'react';
import { api, ApiClientError } from '../../api/client';
import type {
  CaptionTrackData,
  ContactSheetData,
  DualRenderResultData,
  HardwareProfileData,
  RenderQAReportData,
  ScenePreviewData,
  StoryboardQualityAuditData,
  StyleBlueprintData,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, Panel } from '../ui/Primitives';

interface FilmmakingPipelinePanelProps {
  projectId: string;
  projectTitle: string;
  onRefresh: () => Promise<void>;
  onSuccess: (msg: string) => void;
}

export function FilmmakingPipelinePanel({
  projectId,
  projectTitle,
  onRefresh,
  onSuccess,
}: FilmmakingPipelinePanelProps) {
  const [hw, setHw] = useState<HardwareProfileData | null>(null);
  const [blueprints, setBlueprints] = useState<StyleBlueprintData[]>([]);
  const [activeBlueprint, setActiveBlueprint] = useState<StyleBlueprintData | null>(null);
  const [newBpTitle, setNewBpTitle] = useState('');
  const [bpMarkdownDraft, setBpMarkdownDraft] = useState('');

  const [captionTrack, setCaptionTrack] = useState<CaptionTrackData | null>(null);
  const [captionTranscript, setCaptionTranscript] = useState('');
  const [captionPreset, setCaptionPreset] = useState<'TIKTOK_BOLD_POP' | 'CINEMATIC_CLEAN' | 'NEON_KARAOKE'>('TIKTOK_BOLD_POP');
  const [groupingMode, setGroupingMode] = useState<'SEMANTIC_PHRASE' | 'GROUP_1_3_WORDS' | 'SENTENCE'>('SEMANTIC_PHRASE');
  const [keywordsText, setKeywordsText] = useState('tương lai, lập trình viên, thành phố, công nghệ');
  const [storyboardAudit, setStoryboardAudit] = useState<StoryboardQualityAuditData | null>(null);
  const [contactSheet, setContactSheet] = useState<ContactSheetData | null>(null);
  const [scenePreview, setScenePreview] = useState<ScenePreviewData | null>(null);

  const [presetKey, setPresetKey] = useState<'PREVIEW_540P' | 'TIKTOK_1080P' | 'YOUTUBE_1080P' | 'HIGH_VERTICAL_1440P'>('TIKTOK_1080P');
  const [fps, setFps] = useState<15 | 24 | 30 | 60>(30);
  const [renderClean, setRenderClean] = useState(true);
  const [renderCaptioned, setRenderCaptioned] = useState(true);
  const [confirm1440p, setConfirm1440p] = useState(false);

  const [qaReport, setQaReport] = useState<RenderQAReportData | null>(null);
  const [lastDualRender, setLastDualRender] = useState<DualRenderResultData | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setError(null);
    try {
      const [hwData, bps, cap, qa, sbAudit] = await Promise.all([
        api.getHardwareProfile(),
        api.listStyleBlueprints(),
        api.getCaptionTrack(projectId),
        api.getProjectQaCheck(projectId),
        api.auditStoryboardQuality(projectId),
      ]);
      setHw(hwData);
      setBlueprints(bps);
      setStoryboardAudit(sbAudit);
      if (bps.length > 0 && !activeBlueprint) {
        setActiveBlueprint(bps[0]);
        setBpMarkdownDraft(bps[0].markdown_content);
      }
      setCaptionTrack(cap);
      if (cap) {
        setCaptionPreset(cap.preset);
        setGroupingMode(cap.grouping_mode);
        setKeywordsText(cap.highlighted_keywords.join(', '));
      }
      setQaReport(qa);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải dữ liệu Filmmaking Pipeline.');
    }
  };

  useEffect(() => {
    void loadData();
  }, [projectId]);

  const handleCreateBlueprint = async () => {
    if (!newBpTitle.trim()) return;
    setBusy('create-bp');
    setError(null);
    try {
      const created = await api.createStyleBlueprint({ title: newBpTitle.trim() });
      setBlueprints((prev) => [created, ...prev]);
      setActiveBlueprint(created);
      setBpMarkdownDraft(created.markdown_content);
      setNewBpTitle('');
      onSuccess(`Đã tạo Style Blueprint "${created.title}" (v${created.version_no}).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo Style Blueprint.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveBlueprint = async () => {
    if (!activeBlueprint) return;
    setBusy('save-bp');
    setError(null);
    try {
      const updated = await api.updateStyleBlueprint(activeBlueprint.id, {
        markdown_content: bpMarkdownDraft,
        change_note: 'Chỉnh sửa STYLE_BLUEPRINT.md từ giao diện',
      });
      setActiveBlueprint(updated);
      setBlueprints((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      onSuccess(`Đã lưu phiên bản v${updated.version_no} cho STYLE_BLUEPRINT.md.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu Style Blueprint.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveBlueprint = async () => {
    if (!activeBlueprint) return;
    setBusy('approve-bp');
    setError(null);
    try {
      const approved = await api.approveStyleBlueprint(activeBlueprint.id, 'Phê duyệt Style Blueprint cho AI Director');
      setActiveBlueprint(approved);
      setBlueprints((prev) => prev.map((b) => (b.id === approved.id ? approved : b)));
      onSuccess(`Đã phê duyệt STYLE_BLUEPRINT.md "${approved.title}".`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phê duyệt Style Blueprint.');
    } finally {
      setBusy(null);
    }
  };

  const handleBuildCaptions = async () => {
    setBusy('build-cap');
    setError(null);
    try {
      const keywords = keywordsText
        .split(',')
        .map((k) => k.trim())
        .filter(Boolean);
      const created = await api.buildCaptionTrack(projectId, {
        title: `Phụ đề ${projectTitle}`,
        transcript_text: captionTranscript.trim() || undefined,
        preset: captionPreset,
        grouping_mode: groupingMode,
        words_per_group: 3,
        highlighted_keywords: keywords,
      });
      setCaptionTrack(created);
      const qa = await api.getProjectQaCheck(projectId);
      setQaReport(qa);
      onSuccess(`Đã tạo words.json (${created.word_count} từ) & captions.ass (${created.groups.length} cụm phụ đề).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo phụ đề tự động.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveCaptions = async () => {
    setBusy('approve-cap');
    setError(null);
    try {
      const keywords = keywordsText
        .split(',')
        .map((k) => k.trim())
        .filter(Boolean);
      const updated = await api.updateCaptionTrack(projectId, {
        preset: captionPreset,
        grouping_mode: groupingMode,
        highlighted_keywords: keywords,
        approve_proofread: true,
      });
      setCaptionTrack(updated);
      const qa = await api.getProjectQaCheck(projectId);
      setQaReport(qa);
      onSuccess('Đã duyệt soát lỗi phụ đề (proofread_status=APPROVED) và cập nhật words.json + captions.ass.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể duyệt phụ đề.');
    } finally {
      setBusy(null);
    }
  };

  const handleDualRender = async () => {
    setBusy('dual-render');
    setError(null);
    try {
      const result = await api.executeDualFilmmakingRender(projectId, {
        title: projectTitle,
        preset_key: presetKey,
        fps,
        production_mode: 'MOTION_GRAPHICS',
        render_clean_master: renderClean,
        render_captioned_final: renderCaptioned,
        confirm_high_res_on_igpu: confirm1440p,
        allow_unproofread_captions: false,
      });
      setLastDualRender(result);
      setQaReport(result.qa_report);
      await onRefresh();
      onSuccess(
        `Render tuần tự thành công (${result.target_width}×${result.target_height} @ ${result.fps}fps) — QA: ${result.qa_report.overall_status}.`,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể thực thi Dual Render Three.js + Remotion.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* Hardware Profile Banner (Intel UHD 730 / 16GB RAM Safe Mode) */}
      <Panel className="p-4 border-secondary/40 bg-panel flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon name="deployed_code" className="text-secondary text-[20px]" />
            <h2 className="font-headline text-title-lg text-on-surface">
              Antigravity AI Filmmaking Pipeline · Three.js 2D-trong-3D + Caption Engine
            </h2>
          </div>
          {hw && (
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="secondary">{hw.gpu_name}</Badge>
              <Badge tone="neutral">{hw.total_ram_gb} GB RAM</Badge>
              <Badge tone={hw.cuda_available ? 'success' : 'warning'}>
                {hw.cuda_available ? 'CUDA sẵn sàng' : `iGPU Safe · concurrency=${hw.recommended_three_concurrency}`}
              </Badge>
            </div>
          )}
        </div>
        {hw && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-body-sm text-on-surface-muted font-body">
            {hw.optimization_rules.map((rule, idx) => (
              <div key={idx} className="flex items-start gap-1.5">
                <Icon name="check_circle" className="text-success text-[15px] mt-0.5 shrink-0" />
                <span>{rule}</span>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* Grid: Caption Engine + Dual Master Render & QA */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {/* 1. Caption Engine (words.json + captions.ass) */}
        <Panel className="p-5 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-headline text-title-md text-on-surface">
                Caption Engine (words.json &amp; captions.ass)
              </h3>
              <p className="font-body text-body-sm text-on-surface-muted">
                Tạo phụ đề 1–3 từ/nhóm hoặc theo câu, tô sáng từ khóa tiếng Việt chuẩn Unicode và soát lỗi trước khi render.
              </p>
            </div>
            {captionTrack && (
              <Badge tone={captionTrack.proofread_status === 'APPROVED' ? 'success' : 'warning'}>
                {captionTrack.proofread_status === 'APPROVED' ? 'Đã soát lỗi' : 'Nháp · Cần soát lỗi'}
              </Badge>
            )}
          </div>

          <textarea
            value={captionTranscript}
            onChange={(e) => setCaptionTranscript(e.target.value)}
            rows={3}
            placeholder="Nhập/dán lời thoại tiếng Việt (bỏ trống sẽ tự lấy lời thoại từ Storyboard của dự án)..."
            className="w-full p-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Preset phụ đề</span>
              <select
                value={captionPreset}
                onChange={(e) => setCaptionPreset(e.target.value as typeof captionPreset)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value="TIKTOK_BOLD_POP">TikTok Bold Pop (1–3 từ nổi bật)</option>
                <option value="CINEMATIC_CLEAN">Cinematic Clean (Gọn thanh lịch)</option>
                <option value="NEON_KARAOKE">Neon Karaoke (Viền tím phát sáng)</option>
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Chế độ nhóm từ</span>
              <select
                value={groupingMode}
                onChange={(e) => setGroupingMode(e.target.value as typeof groupingMode)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value="SEMANTIC_PHRASE">Cụm nghĩa tiếng Việt tự nhiên (M10.2 · Khuyên dùng)</option>
                <option value="GROUP_1_3_WORDS">Cụm ngắn 2–4 từ (Nhịp dọc nhanh)</option>
                <option value="SENTENCE">Theo câu hoàn chỉnh</option>
              </select>
            </label>
          </div>

          <label className="flex flex-col gap-1">
            <span className="font-label text-label-sm text-on-surface-muted">
              Từ khóa tô sáng (phân cách bằng dấu phẩy)
            </span>
            <input
              type="text"
              value={keywordsText}
              onChange={(e) => setKeywordsText(e.target.value)}
              className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
            />
          </label>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleBuildCaptions}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="subtitles" className="text-[17px]" />
              <span>{busy === 'build-cap' ? 'Đang tạo...' : 'Tạo words.json & captions.ass'}</span>
            </button>
            {captionTrack && (
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleApproveCaptions}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded bg-success text-background font-label text-label-md hover:opacity-90 disabled:opacity-50"
              >
                <Icon name="verified" className="text-[17px]" />
                <span>Duyệt soát lỗi phụ đề</span>
              </button>
            )}
            {captionTrack?.words_json_url && (
              <a
                href={captionTrack.words_json_url}
                download="words.json"
                className="inline-flex items-center gap-1 px-3 py-2 rounded bg-elevated border border-border font-label text-label-sm text-on-surface hover:border-secondary"
              >
                <Icon name="download" className="text-[15px]" />
                <span>words.json</span>
              </a>
            )}
            {captionTrack?.captions_ass_url && (
              <a
                href={captionTrack.captions_ass_url}
                download="captions.ass"
                className="inline-flex items-center gap-1 px-3 py-2 rounded bg-elevated border border-border font-label text-label-sm text-on-surface hover:border-secondary"
              >
                <Icon name="download" className="text-[15px]" />
                <span>captions.ass</span>
              </a>
            )}
          </div>

          {captionTrack && (
            <div className="p-3 rounded bg-background border border-border flex flex-col gap-2">
              <div className="flex items-center justify-between text-label-sm font-mono text-on-surface-muted">
                <span>Nguồn timing: {captionTrack.timing_source}</span>
                <span>{captionTrack.groups.length} cụm · {captionTrack.word_count} từ</span>
              </div>
              <p className="text-body-sm text-on-surface-muted font-body">
                {captionTrack.timing_provenance_note}
              </p>
              <div className="max-h-40 overflow-y-auto flex flex-col gap-1.5 pr-1">
                {captionTrack.groups.map((g) => (
                  <div
                    key={g.group_index}
                    className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded bg-panel border border-border/60 text-body-sm"
                  >
                    <span className="font-mono text-secondary shrink-0">
                      {g.start_sec.toFixed(2)}s – {g.end_sec.toFixed(2)}s
                    </span>
                    <span className="font-body text-on-surface truncate">{g.text}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Panel>

        {/* 2. Dual Render (Clean Master + Captioned Final) & 8-Point QA Report */}
        <Panel className="p-5 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-headline text-title-md text-on-surface">
                Xuất 2 bản (Clean Master + Captioned) &amp; Kiểm tra QA
              </h3>
              <p className="font-body text-body-sm text-on-surface-muted">
                Render tuần tự tối ưu cho Intel UHD Graphics 730: luôn giữ cả bản sạch không chữ và bản có phụ đề.
              </p>
            </div>
            {qaReport && (
              <Badge
                tone={
                  qaReport.overall_status === 'PASS'
                    ? 'success'
                    : qaReport.overall_status === 'PASS_WITH_WARNINGS'
                      ? 'warning'
                      : 'error'
                }
              >
                QA: {qaReport.overall_status}
              </Badge>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Preset độ phân giải</span>
              <select
                value={presetKey}
                onChange={(e) => setPresetKey(e.target.value as typeof presetKey)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value="PREVIEW_540P">Xem trước nhẹ · 540×960 (Low-Memory)</option>
                <option value="TIKTOK_1080P">TikTok chuẩn · 1080×1920 (Khuyên dùng)</option>
                <option value="YOUTUBE_1080P">YouTube ngang · 1920×1080</option>
                <option value="HIGH_VERTICAL_1440P">Dọc siêu nét · 1440×2560 (Cần xác nhận iGPU)</option>
              </select>
            </label>

            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tốc độ khung hình (FPS)</span>
              <select
                value={fps}
                onChange={(e) => setFps(Number(e.target.value) as typeof fps)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value={15}>15 FPS (Xem trước nhanh)</option>
                <option value={24}>24 FPS (Điện ảnh)</option>
                <option value={30}>30 FPS (Chuẩn đề xuất)</option>
                <option value={60}>60 FPS (Nặng GPU)</option>
              </select>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-4 font-body text-body-sm text-on-surface">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={renderClean}
                onChange={(e) => setRenderClean(e.target.checked)}
              />
              <span>Xuất Clean Master (không phụ đề)</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={renderCaptioned}
                onChange={(e) => setRenderCaptioned(e.target.checked)}
              />
              <span>Xuất Captioned Final (có phụ đề động)</span>
            </label>
          </div>

          {presetKey === 'HIGH_VERTICAL_1440P' && hw && !hw.cuda_available && (
            <label className="p-2.5 rounded bg-warning/10 border border-warning/40 text-body-sm text-on-surface flex items-start gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={confirm1440p}
                onChange={(e) => setConfirm1440p(e.target.checked)}
                className="mt-1"
              />
              <span>{hw.high_res_1440p_warning} (Tôi đã kiểm thử 1080×1920 ổn định và xác nhận chạy 1440×2560).</span>
            </label>
          )}

          <button
            type="button"
            disabled={busy !== null || (!renderClean && !renderCaptioned)}
            onClick={handleDualRender}
            className="inline-flex items-center justify-center gap-2 h-10 px-4 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-50"
          >
            <Icon name="movie_filter" className="text-[18px]" />
            <span>
              {busy === 'dual-render'
                ? 'Đang render tuần tự Three.js + Remotion...'
                : 'Chạy Render tuần tự & Tạo báo cáo QA'}
            </span>
          </button>

          {qaReport && (
            <div className="flex flex-col gap-1.5 pt-1">
              <div className="font-label text-label-sm text-on-surface-muted uppercase tracking-wider">
                8 hạng mục QA tự động
              </div>
              <div className="grid grid-cols-1 gap-1.5 max-h-52 overflow-y-auto pr-1">
                {qaReport.checks.map((c) => (
                  <div
                    key={c.check_key}
                    className="p-2 rounded bg-background border border-border/70 flex items-start justify-between gap-2 text-body-sm"
                  >
                    <div>
                      <div className="font-label text-on-surface">{c.label}</div>
                      <div className="text-on-surface-muted text-xs">{c.detail}</div>
                    </div>
                    <Badge
                      tone={c.status === 'PASS' ? 'success' : c.status === 'WARNING' ? 'warning' : 'error'}
                    >
                      {c.status}
                    </Badge>
                  </div>
                ))}
              </div>
            </div>
          )}

          {lastDualRender && (
            <div className="p-3 rounded bg-success-container/50 border border-success/40 text-body-sm text-on-surface flex flex-col gap-1">
              <div className="font-label text-success">Hoàn tất xuất bản kép ({lastDualRender.preset_key})</div>
              {lastDualRender.report_markdown_path && (
                <div className="font-mono text-xs text-on-surface-muted break-all">
                  Báo cáo: {lastDualRender.report_markdown_path}
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>

      {/* 2B. M10.2 Storyboard Quality Audit, Contact Sheet & Per-Scene Review (Zero Full Re-Render!) */}
      <Panel className="p-5 flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-headline text-title-md text-on-surface">
              Đánh giá Storyboard AI Director, Contact Sheet &amp; Duyệt từng cảnh (M10.2)
            </h3>
            <p className="font-body text-body-sm text-on-surface-muted">
              Duyệt, đổi góc máy, đổi hành động nhân vật, đổi bối cảnh 3D hoặc xem trước riêng từng cảnh mà không cần render lại toàn bộ video.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {storyboardAudit && (
              <Badge
                tone={
                  storyboardAudit.overall_status === 'PASS'
                    ? 'success'
                    : storyboardAudit.overall_status === 'PASS_WITH_WARNINGS'
                      ? 'warning'
                      : 'error'
                }
              >
                Storyboard: {storyboardAudit.overall_status} ({storyboardAudit.unique_cameras} góc máy · {storyboardAudit.unique_environments} bối cảnh)
              </Badge>
            )}
            <button
              type="button"
              disabled={busy !== null}
              onClick={async () => {
                setBusy('contact-sheet');
                setError(null);
                try {
                  const cs = await api.generateContactSheet(projectId);
                  setContactSheet(cs);
                  onSuccess(`Đã tạo Contact Sheet cho ${cs.scene_count} phân cảnh.`);
                } catch (err) {
                  setError(err instanceof ApiClientError ? err.message : 'Không thể tạo Contact Sheet.');
                } finally {
                  setBusy(null);
                }
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded bg-secondary text-background font-label text-label-md hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="grid_view" className="text-[17px]" />
              <span>{busy === 'contact-sheet' ? 'Đang tạo Contact Sheet...' : 'Tạo Contact Sheet'}</span>
            </button>
          </div>
        </div>

        {storyboardAudit && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
            {storyboardAudit.criteria.map((cr) => (
              <div key={cr.criterion_key} className="p-2.5 rounded bg-background border border-border flex items-start justify-between gap-2">
                <div className="text-xs">
                  <div className="font-label text-on-surface">{cr.label}</div>
                  <div className="text-on-surface-muted mt-0.5">{cr.detail}</div>
                </div>
                <Badge tone={cr.status === 'PASS' ? 'success' : cr.status === 'WARNING' ? 'warning' : 'error'}>
                  {cr.status}
                </Badge>
              </div>
            ))}
          </div>
        )}

        {contactSheet && (
          <div className="p-3 rounded bg-background border border-secondary/40 flex flex-col gap-2">
            <div className="flex items-center justify-between text-xs font-mono text-secondary">
              <span>Contact Sheet ({contactSheet.scene_count} cảnh)</span>
              <a href={contactSheet.contact_sheet_url} target="_blank" rel="noreferrer" className="underline">
                Mở ảnh gốc
              </a>
            </div>
            <img
              src={contactSheet.contact_sheet_url}
              alt="Contact Sheet"
              className="w-full max-h-96 object-contain rounded border border-border"
            />
          </div>
        )}

        {scenePreview && scenePreview.preview_video_url && (
          <div className="p-3 rounded bg-background border border-primary/50 flex flex-col gap-2">
            <div className="flex items-center justify-between text-xs font-mono text-primary">
              <span>Xem trước riêng {scenePreview.scene_code} ({scenePreview.width}×{scenePreview.height})</span>
              <button type="button" onClick={() => setScenePreview(null)} className="text-on-surface-muted underline">
                Đóng
              </button>
            </div>
            <video src={scenePreview.preview_video_url} controls className="max-h-80 rounded mx-auto" />
          </div>
        )}

        {storyboardAudit && storyboardAudit.scene_scores.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {storyboardAudit.scene_scores.map((sc) => (
              <div key={sc.scene_id} className="p-3 rounded bg-background border border-border flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-label text-label-md text-on-surface">
                    {sc.scene_code} · {sc.title}
                  </div>
                  <Badge
                    tone={
                      sc.review_status === 'APPROVED'
                        ? 'success'
                        : sc.review_status === 'NEEDS_REVISION'
                          ? 'warning'
                          : 'neutral'
                    }
                  >
                    {sc.review_status}
                  </Badge>
                </div>
                <div className="text-xs font-mono text-on-surface-muted">
                  Camera: {sc.camera} · Bối cảnh: {sc.environment} · Nhân vật: {sc.character_pose}
                </div>
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={async () => {
                      setBusy(`app-${sc.scene_id}`);
                      try {
                        await api.reviewFilmmakingScene(projectId, sc.scene_id, { review_status: 'APPROVED' });
                        await loadData();
                        onSuccess(`Đã duyệt ${sc.scene_code}.`);
                      } finally {
                        setBusy(null);
                      }
                    }}
                    className="px-2.5 py-1 rounded bg-success text-background font-label text-xs hover:opacity-90"
                  >
                    Duyệt cảnh
                  </button>
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={async () => {
                      setBusy(`regen-${sc.scene_id}`);
                      try {
                        await api.reviewFilmmakingScene(projectId, sc.scene_id, { regenerate_variation: true });
                        await loadData();
                        onSuccess(`Đã đổi biến thể góc máy / hành động / bối cảnh cho ${sc.scene_code}.`);
                      } finally {
                        setBusy(null);
                      }
                    }}
                    className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-xs text-on-surface"
                  >
                    Đổi biến thể cảnh
                  </button>
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={async () => {
                      setBusy(`prev-${sc.scene_id}`);
                      try {
                        const prev = await api.renderSingleScenePreview(projectId, sc.scene_id, 15);
                        setScenePreview(prev);
                        onSuccess(`Đã render xong preview riêng cho ${sc.scene_code}.`);
                      } finally {
                        setBusy(null);
                      }
                    }}
                    className="px-2.5 py-1 rounded bg-primary text-on-primary font-label text-xs hover:opacity-90"
                  >
                    {busy === `prev-${sc.scene_id}` ? 'Đang render...' : 'Preview riêng cảnh này'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* 3. Creative Memory — Style Blueprint Editor (STYLE_BLUEPRINT.md) */}
      <Panel className="p-5 flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-headline text-title-md text-on-surface">
              Trí nhớ sáng tạo · Style Blueprint Editor (STYLE_BLUEPRINT.md)
            </h3>
            <p className="font-body text-body-sm text-on-surface-muted">
              Tổng hợp phong cách hình ảnh, camera, ánh sáng, nhịp dựng thành tài liệu có phiên bản &amp; JSON truy xuất RAG cho AI Director (không fine-tune model).
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={newBpTitle}
              onChange={(e) => setNewBpTitle(e.target.value)}
              placeholder="Tên Style Blueprint mới..."
              className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
            />
            <button
              type="button"
              disabled={busy !== null || !newBpTitle.trim()}
              onClick={handleCreateBlueprint}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-secondary text-background font-label text-label-md hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="add" className="text-[17px]" />
              <span>Tạo Blueprint</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="flex flex-col gap-2 max-h-72 overflow-y-auto">
            {blueprints.length === 0 ? (
              <div className="p-4 rounded bg-background border border-border text-body-sm text-on-surface-muted">
                Chưa có Style Blueprint nào. Nhập tên và bấm <strong>Tạo Blueprint</strong>.
              </div>
            ) : (
              blueprints.map((bp) => (
                <button
                  key={bp.id}
                  type="button"
                  onClick={() => {
                    setActiveBlueprint(bp);
                    setBpMarkdownDraft(bp.markdown_content);
                  }}
                  className={`p-3 rounded text-left border transition-colors ${
                    activeBlueprint?.id === bp.id
                      ? 'bg-elevated border-primary'
                      : 'bg-background border-border hover:border-secondary'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-label text-label-md text-on-surface truncate">{bp.title}</span>
                    <Badge tone={bp.approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                      v{bp.version_no}
                    </Badge>
                  </div>
                  <div className="mt-1 text-xs text-on-surface-muted font-mono">
                    {bp.approval_status} · {bp.versions_history.length} phiên bản
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-2 flex flex-col gap-2">
            {activeBlueprint ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs text-secondary">
                    STYLE_BLUEPRINT.md · v{activeBlueprint.version_no} ({activeBlueprint.approval_status})
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={handleSaveBlueprint}
                      className="px-3 py-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
                    >
                      Lưu phiên bản mới
                    </button>
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={handleApproveBlueprint}
                      className="px-3 py-1.5 rounded bg-success text-background font-label text-label-sm hover:opacity-90"
                    >
                      Phê duyệt Blueprint
                    </button>
                  </div>
                </div>
                <textarea
                  value={bpMarkdownDraft}
                  onChange={(e) => setBpMarkdownDraft(e.target.value)}
                  rows={11}
                  className="w-full p-3 rounded bg-background border border-border text-on-surface font-mono text-xs leading-relaxed"
                />
              </>
            ) : (
              <div className="p-6 rounded bg-background border border-border text-body-sm text-on-surface-muted">
                Chọn một Style Blueprint bên trái để xem, chỉnh sửa hoặc phê duyệt.
              </div>
            )}
          </div>
        </div>
      </Panel>
    </div>
  );
}
