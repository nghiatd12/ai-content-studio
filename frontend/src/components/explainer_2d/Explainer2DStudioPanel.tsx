import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Player } from '@remotion/player';
import { AIContentStudioVideo } from '../../../../remotion/src/composition/AIContentStudioVideo';
import {
  computeTotalFrames,
  type MotionCompositionProps,
} from '../../../../remotion/src/composition/types';
import { api, ApiClientError } from '../../api/client';
import type {
  Explainer2DCatalogData,
  Explainer2DRenderResultData,
  RemotionMotionComposition,
  RemotionWorkspaceData,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../ui/Primitives';

interface Props {
  projectId: string;
  projectTitle: string;
  remotionWs: RemotionWorkspaceData | null;
  onRefresh: () => Promise<void>;
  onSuccess: (msg: string) => void;
}

export function Explainer2DStudioPanel({
  projectId,
  projectTitle,
  remotionWs,
  onRefresh,
  onSuccess,
}: Props) {
  const [catalog, setCatalog] = useState<Explainer2DCatalogData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [themeKey, setThemeKey] = useState('BIO_FILTRATION_GARDEN');
  const [topicInput, setTopicInput] = useState(projectTitle);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [renderResult, setRenderResult] = useState<Explainer2DRenderResultData | null>(null);

  const [comp, setComp] = useState<RemotionMotionComposition | null>(
    remotionWs?.composition_record?.production_mode === 'EXPLAINER_2D'
      ? remotionWs.composition_record.composition
      : null,
  );

  // Scene edit buffer
  const [editTitle, setEditTitle] = useState('');
  const [editComposition, setEditComposition] = useState('WIDE_EXPLAINER');
  const [editTransition, setEditTransition] = useState('CAMERA_PAN');
  const [editCamera, setEditCamera] = useState('PAN_X');
  const [editWaterState, setEditWaterState] = useState('FILTERING');
  const [editCharAction, setEditCharAction] = useState('POINTING');
  const [editCaptions, setEditCaptions] = useState('');

  useEffect(() => {
    setTopicInput(projectTitle);
    const load = async () => {
      setLoading(true);
      try {
        const cat = await api.getExplainer2DCatalog();
        setCatalog(cat);
      } catch (err) {
        setError(err instanceof ApiClientError ? err.message : 'Không thể tải danh mục EXPLAINER_2D.');
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [projectId]);

  useEffect(() => {
    if (remotionWs?.composition_record?.production_mode === 'EXPLAINER_2D') {
      setComp(remotionWs.composition_record.composition);
    } else {
      setComp(null);
    }
  }, [remotionWs]);

  const activeScene = comp?.scenes?.[selectedIdx] ?? null;

  useEffect(() => {
    if (!activeScene) return;
    const ex = (activeScene.explainer_2d_scene ?? {}) as Record<string, unknown>;
    setEditTitle(String(ex.title ?? activeScene.title));
    setEditComposition(String(ex.compositionPreset ?? 'WIDE_EXPLAINER'));
    setEditTransition(String(ex.transitionIn ?? 'CAMERA_PAN'));
    setEditCamera(String(ex.cameraMotion ?? 'PAN_X'));
    const cut = (ex.cutaway ?? {}) as Record<string, unknown>;
    const basins = Array.isArray(cut.basins) ? (cut.basins as Array<Record<string, unknown>>) : [];
    setEditWaterState(String(basins[0]?.waterState ?? 'FILTERING'));
    const chars = Array.isArray(ex.characters) ? (ex.characters as Array<Record<string, unknown>>) : [];
    setEditCharAction(String(chars[0]?.action ?? 'POINT'));
    const segs = Array.isArray(ex.captionSegments)
      ? (ex.captionSegments as Array<{ text: string }>)
      : [];
    setEditCaptions(segs.map((s) => s.text).join('\n'));
  }, [activeScene]);

  const previewProps = useMemo<MotionCompositionProps | null>(() => {
    if (!comp) return null;
    return comp as unknown as MotionCompositionProps;
  }, [comp]);

  const totalFrames = useMemo(
    () => (previewProps ? computeTotalFrames(previewProps) : 270),
    [previewProps],
  );

  const handleGenerate = async () => {
    setBusy('generate');
    setError(null);
    try {
      const rec = await api.generateExplainer2D(projectId, {
        topic: topicInput.trim() || projectTitle,
        theme_key: themeKey,
        aspect_ratio: '9:16',
        fps: 30,
        target_duration_seconds: 72,
      });
      setComp(rec.composition);
      setSelectedIdx(0);
      await onRefresh();
      onSuccess(`Đã khởi tạo kịch bản EXPLAINER_2D (${rec.composition.scenes.length} cảnh · ${rec.total_duration_sec}s).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể khởi tạo EXPLAINER_2D.');
    } finally {
      setBusy(null);
    }
  };

  const handlePatchScene = async () => {
    if (!activeScene) return;
    setBusy('patch');
    setError(null);
    try {
      const phrases = editCaptions
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const rec = await api.patchExplainer2DScene(projectId, activeScene.scene_id, {
        title: editTitle.trim(),
        composition_preset: editComposition,
        transition_in: editTransition,
        camera_motion: editCamera,
        water_state: editWaterState,
        character_action: editCharAction,
        caption_phrases: phrases.length > 0 ? phrases : undefined,
        timing_provenance: 'USER_EDITED',
      });
      setComp(rec.composition);
      await onRefresh();
      onSuccess(`Đã cập nhật riêng cảnh ${activeScene.scene_code} mà không ảnh hưởng các cảnh đã duyệt khác.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu chỉnh sửa cảnh.');
    } finally {
      setBusy(null);
    }
  };

  const handleRender = async (preset: 'PREVIEW_540P' | 'FINAL_1080P') => {
    setBusy(preset);
    setError(null);
    try {
      const res = await api.renderExplainer2D(projectId, {
        title: `${topicInput.trim() || projectTitle} (${preset})`,
        preset,
        fps: preset === 'PREVIEW_540P' ? 15 : 30,
        generate_contact_sheet: true,
      });
      setRenderResult(res);
      await onRefresh();
      onSuccess(`Đã render thực tế EXPLAINER_2D (${res.width}×${res.height} @ ${res.fps}fps) · QA: ${res.qa_overall_status}.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Render EXPLAINER_2D thất bại.');
    } finally {
      setBusy(null);
    }
  };

  if (loading || !catalog) {
    return <LoadingCard label="Đang tải Studio Giải Thích Quy Trình 2D (M11.1)..." />;
  }

  return (
    <div className="flex flex-col gap-5">
      <Panel className="p-5 flex flex-wrap items-center justify-between gap-4 border-primary/40">
        <div className="flex flex-col gap-1.5 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="primary">M11.1 · EXPLAINER_2D</Badge>
            <Badge tone="success">12 SVG Components · FREE_ONLY (0 USD)</Badge>
            <Badge tone="secondary">Mặt cắt Cutaway · Word-Highlight Caption</Badge>
          </div>
          <h2 className="font-headline text-headline-md text-on-surface">
            Studio Hoạt Hình 2D Giải Thích Quy Trình (Cutaway &amp; Trạng Thái Động)
          </h2>
          <p className="font-body text-body-md text-on-surface-muted">
            Bối cảnh 3 dải (Bầu trời + Mặt đất trượt ngang + Mặt cắt lòng đất/bể nước), 14 đối tượng đổi trạng thái theo lời thuyết minh, mũi tên quy trình, nhãn nhân quả và phụ đề highlight từng từ tiếng Việt.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={themeKey}
            onChange={(e) => setThemeKey(e.target.value)}
            className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
          >
            {catalog.themes.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy !== null}
            onClick={handleGenerate}
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
          >
            <Icon name="auto_awesome" className="text-[18px]" />
            <span>{busy === 'generate' ? 'Đang tạo...' : comp ? 'Tạo lại quy trình 2D' : 'Khởi tạo EXPLAINER_2D'}</span>
          </button>
        </div>
      </Panel>

      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* LEFT 7 COLS: Storyboard Scene Editor + Render & QA */}
        <div className="xl:col-span-7 flex flex-col gap-4">
          <Panel className="p-4 flex flex-col gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Chủ đề quy trình giải thích</span>
              <input
                type="text"
                value={topicInput}
                onChange={(e) => setTopicInput(e.target.value)}
                className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              />
            </label>

            {comp && comp.scenes.length > 0 && (
              <>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {comp.scenes.map((sc, idx) => (
                    <button
                      key={sc.scene_id}
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      className={`px-3 py-1.5 rounded border font-label text-label-sm ${
                        idx === selectedIdx
                          ? 'border-primary bg-primary/15 text-on-surface'
                          : 'border-border bg-elevated text-on-surface-muted hover:text-on-surface'
                      }`}
                    >
                      {sc.scene_code} · {sc.duration_sec}s
                    </button>
                  ))}
                </div>

                {activeScene && (
                  <div className="p-3.5 rounded bg-elevated border border-border flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <span className="font-headline text-title-sm text-on-surface">
                        Chỉnh sửa riêng cảnh {activeScene.scene_code}
                      </span>
                      <Badge tone="neutral">
                        Provenance: {String((activeScene.explainer_2d_scene as Record<string, unknown> | undefined)?.timingProvenance ?? 'AUDIO_ANALYSIS_DRAFT')}
                      </Badge>
                    </div>

                    <input
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-sm"
                    />

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <label className="flex flex-col gap-1">
                        <span className="text-[11px] font-label text-on-surface-muted">Kiểu Composition (5 preset M11.1.1)</span>
                        <select
                          value={editComposition}
                          onChange={(e) => setEditComposition(e.target.value)}
                          className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-body-sm"
                        >
                          {catalog.composition_presets.map((cp) => (
                            <option key={cp.key} value={cp.key}>{cp.label}</option>
                          ))}
                        </select>
                      </label>

                      <label className="flex flex-col gap-1">
                        <span className="text-[11px] font-label text-on-surface-muted">Chuyển cảnh (5 transition)</span>
                        <select
                          value={editTransition}
                          onChange={(e) => setEditTransition(e.target.value)}
                          className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-body-sm"
                        >
                          {catalog.transition_presets.map((tp) => (
                            <option key={tp.key} value={tp.key}>{tp.label}</option>
                          ))}
                        </select>
                      </label>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                      <label className="flex flex-col gap-1">
                        <span className="text-[11px] font-label text-on-surface-muted">Chuyển động máy</span>
                        <select
                          value={editCamera}
                          onChange={(e) => setEditCamera(e.target.value)}
                          className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-body-sm"
                        >
                          {catalog.camera_motions.map((c) => (
                            <option key={c.key} value={c.key}>{c.label}</option>
                          ))}
                        </select>
                      </label>

                      <label className="flex flex-col gap-1">
                        <span className="text-[11px] font-label text-on-surface-muted">Trạng thái mặt cắt nước</span>
                        <select
                          value={editWaterState}
                          onChange={(e) => setEditWaterState(e.target.value)}
                          className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-body-sm"
                        >
                          {catalog.water_states.map((w) => (
                            <option key={w.key} value={w.key}>{w.label}</option>
                          ))}
                        </select>
                      </label>

                      <label className="flex flex-col gap-1">
                        <span className="text-[11px] font-label text-on-surface-muted">Hành động nhân vật</span>
                        <select
                          value={editCharAction}
                          onChange={(e) => setEditCharAction(e.target.value)}
                          className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-body-sm"
                        >
                          {catalog.character_actions.map((a) => (
                            <option key={a.key} value={a.key}>{a.label}</option>
                          ))}
                        </select>
                      </label>
                    </div>

                    <label className="flex flex-col gap-1">
                      <span className="text-[11px] font-label text-on-surface-muted">
                        Cụm phụ đề Word-Highlight tiếng Việt (mỗi dòng 1 cụm)
                      </span>
                      <textarea
                        rows={3}
                        value={editCaptions}
                        onChange={(e) => setEditCaptions(e.target.value)}
                        className="p-2.5 rounded bg-panel border border-border text-on-surface font-body text-body-sm"
                      />
                    </label>

                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={handlePatchScene}
                      className="self-start h-8 px-3.5 rounded bg-primary text-on-primary font-label text-label-sm"
                    >
                      {busy === 'patch' ? 'Đang lưu...' : 'Lưu riêng phân cảnh này'}
                    </button>
                  </div>
                )}
              </>
            )}
          </Panel>

          {/* Render & QA Panel */}
          <Panel className="p-4 flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-headline text-title-sm text-on-surface">
                Xuất Video Thực Tế &amp; Tạo Contact Sheet QA
              </h3>
              <Badge tone="success">1080×1920 · 30 FPS · H.264/AAC</Badge>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleRender('PREVIEW_540P')}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-secondary text-bg font-label text-label-md"
              >
                <Icon name="preview" className="text-[18px]" />
                <span>{busy === 'PREVIEW_540P' ? 'Đang render 540p...' : 'Render Preview 540p (15fps)'}</span>
              </button>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleRender('FINAL_1080P')}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-success text-bg font-label text-label-md"
              >
                <Icon name="movie" className="text-[18px]" />
                <span>{busy === 'FINAL_1080P' ? 'Đang render 1080×1920...' : 'Render Final 1080×1920 (30fps)'}</span>
              </button>
            </div>

            {renderResult && (
              <div className="p-3 rounded bg-elevated border border-success/40 flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <span className="font-label text-label-md text-success">
                    QA: {renderResult.qa_overall_status} ({renderResult.width}×{renderResult.height} @ {renderResult.fps}fps)
                  </span>
                  <Link to="/video-library" className="font-label text-label-sm text-primary hover:underline">
                    Mở Thư viện video →
                  </Link>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  {renderResult.qa_checks.map((c) => (
                    <div key={c.check_key} className="text-[11px] p-2 rounded bg-panel border border-border">
                      <strong className="text-on-surface">[{c.status}] {c.label}:</strong>{' '}
                      <span className="text-on-surface-muted">{c.detail}</span>
                    </div>
                  ))}
                </div>
                {renderResult.contact_sheet_url && (
                  <img
                    src={renderResult.contact_sheet_url}
                    alt="EXPLAINER_2D Contact Sheet"
                    className="max-h-80 rounded border border-border object-contain"
                  />
                )}
              </div>
            )}
          </Panel>
        </div>

        {/* RIGHT 5 COLS: Live 9:16 Remotion Preview */}
        <Panel className="xl:col-span-5 p-4 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <span className="font-headline text-title-sm text-on-surface">Xem trước hoạt họa 2D (9:16)</span>
            <Badge tone="neutral">{comp ? `${comp.scenes.length} cảnh · ${(totalFrames / (comp.fps || 30)).toFixed(0)}s` : 'Chưa tạo'}</Badge>
          </div>
          {previewProps ? (
            <div className="w-full rounded overflow-hidden border border-border bg-black flex justify-center">
              <Player
                component={AIContentStudioVideo}
                inputProps={previewProps}
                durationInFrames={totalFrames}
                compositionWidth={previewProps.width}
                compositionHeight={previewProps.height}
                fps={previewProps.fps}
                controls
                loop
                style={{ height: 560, aspectRatio: '9 / 16' }}
              />
            </div>
          ) : (
            <div className="h-72 rounded bg-elevated border border-dashed border-border flex items-center justify-center text-on-surface-muted text-body-sm">
              Nhấn "Khởi tạo EXPLAINER_2D" để xem trước hoạt họa mặt cắt 2D
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
