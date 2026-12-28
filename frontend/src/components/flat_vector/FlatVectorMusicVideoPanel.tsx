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
  FlatVectorCatalogData,
  FlatVectorDualAspectRenderData,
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

type StudioSubSection =
  | 'overview'
  | 'assets'
  | 'lyrics'
  | 'timeline'
  | 'typography'
  | 'scenes'
  | 'export';

export function FlatVectorMusicVideoPanel({
  projectId,
  projectTitle,
  remotionWs,
  onRefresh,
  onSuccess,
}: Props) {
  const [catalog, setCatalog] = useState<FlatVectorCatalogData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<StudioSubSection>('scenes');

  // Preview aspect toggle (16:9 horizontal vs 9:16 vertical — adaptive layout!)
  const [previewAspect, setPreviewAspect] = useState<'16:9' | '9:16'>('16:9');
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0);
  const [selectedStyleId, setSelectedStyleId] = useState<string>('');
  const [motifAsset, setMotifAsset] = useState<string>('AnimatedTrain');
  const [bpmInput, setBpmInput] = useState<number>(120);

  // Style Memory save form
  const [presetTitle, setPresetTitle] = useState('Phong cách MV Hoạt Hình Phẳng (Flat Vector)');
  const [presetDesc, setPresetDesc] = useState(
    'Bộ màu khối tương phản mạnh, chữ động tiếng Việt cỡ lớn 30–65%, chuyển cảnh đồ họa mượt theo beat.',
  );

  // Export options
  const [renderPreviewFirst, setRenderPreviewFirst] = useState(false);
  const [renderHorizontal, setRenderHorizontal] = useState(true);
  const [renderVertical, setRenderVertical] = useState(true);
  const [exportResult, setExportResult] = useState<FlatVectorDualAspectRenderData | null>(null);

  // Local editable composition copy
  const [comp, setComp] = useState<RemotionMotionComposition | null>(
    remotionWs?.composition_record?.production_mode === 'FLAT_VECTOR_MUSIC_VIDEO'
      ? remotionWs.composition_record.composition
      : null,
  );

  const loadCatalog = async () => {
    setLoading(true);
    setError(null);
    try {
      const cat = await api.getFlatVectorCatalog();
      setCatalog(cat);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải danh mục Flat Vector MV.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadCatalog();
  }, [projectId]);

  useEffect(() => {
    if (remotionWs?.composition_record?.production_mode === 'FLAT_VECTOR_MUSIC_VIDEO') {
      const c = remotionWs.composition_record.composition;
      setComp(c);
      setBpmInput(c.music_sync?.bpm ?? 120);
      setPreviewAspect(c.width >= c.height ? '16:9' : '9:16');
    } else {
      setComp(null);
    }
  }, [remotionWs]);

  const activeScene = comp?.scenes?.[selectedSceneIdx] ?? null;
  const activeFv = (activeScene?.flat_vector_scene ?? {}) as Record<string, unknown>;

  const previewProps = useMemo<MotionCompositionProps | null>(() => {
    if (!comp) return null;
    const width = previewAspect === '16:9' ? 1920 : 1080;
    const height = previewAspect === '16:9' ? 1080 : 1920;
    return {
      ...(comp as unknown as MotionCompositionProps),
      width,
      height,
      fps: comp.fps || 30,
    };
  }, [comp, previewAspect]);

  const totalFrames = useMemo(
    () => (previewProps ? computeTotalFrames(previewProps) : 30 * 8),
    [previewProps],
  );

  const handleGenerateComposition = async (targetAspect: '16:9' | '9:16' = previewAspect) => {
    setBusy('generate');
    setError(null);
    try {
      const rec = await api.generateFlatVectorComposition(projectId, {
        topic: projectTitle,
        aspect_ratio: targetAspect,
        fps: 30,
        bpm: bpmInput,
        style_blueprint_id: selectedStyleId || null,
        motif_asset: motifAsset,
      });
      setComp(rec.composition);
      setPreviewAspect(targetAspect);
      setSelectedSceneIdx(0);
      await onRefresh();
      onSuccess(`Đã khởi tạo MV Hoạt Hình Phẳng (${rec.composition.scenes.length} phân cảnh · ${targetAspect}).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo cấu hình MV hoạt hình phẳng.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveChanges = async () => {
    if (!comp) return;
    setBusy('save');
    setError(null);
    try {
      await api.saveRemotionComposition(projectId, {
        production_mode: 'FLAT_VECTOR_MUSIC_VIDEO',
        aspect_ratio: previewAspect,
        fps: comp.fps === 60 ? 60 : 30,
        composition: {
          ...comp,
          production_mode: 'FLAT_VECTOR_MUSIC_VIDEO',
          width: previewAspect === '16:9' ? 1920 : 1080,
          height: previewAspect === '16:9' ? 1080 : 1920,
        },
      });
      await onRefresh();
      onSuccess('Đã lưu chỉnh sửa MV Hoạt Hình Phẳng vào cơ sở dữ liệu.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu chỉnh sửa phân cảnh.');
    } finally {
      setBusy(null);
    }
  };

  const updateActiveFlatVectorField = (patch: Record<string, unknown>) => {
    if (!comp || !activeScene) return;
    const updatedScenes = comp.scenes.map((sc, i) => {
      if (i !== selectedSceneIdx) return sc;
      const fv = { ...(sc.flat_vector_scene ?? {}), ...patch };
      return { ...sc, flat_vector_scene: fv };
    });
    setComp({ ...comp, scenes: updatedScenes });
  };

  const handleToggleAssetInScene = (kind: string) => {
    if (!comp || !activeScene || kind === 'AnimatedObjects') return;
    const currentObjs = Array.isArray(activeFv.objects)
      ? ([...(activeFv.objects as Array<Record<string, unknown>>)])
      : [];
    const existsIdx = currentObjs.findIndex((o) => o.kind === kind);
    if (existsIdx >= 0) {
      currentObjs.splice(existsIdx, 1);
    } else {
      currentObjs.push({
        id: `usr-${kind}-${Date.now()}`,
        kind,
        xPct: 50,
        yPct: 72,
        scale: 0.9,
        color: '#FFD84D',
        secondaryColor: '#5BE3B6',
        movement: kind === 'AnimatedTrain' || kind === 'Vehicles' ? 'GLIDE_HORIZONTAL' : 'FLOAT_BOB',
        direction: 'LTR',
        entrance: 'POP',
        depthLayer: 3,
      });
    }
    updateActiveFlatVectorField({ objects: currentObjs });
  };

  const handleSaveStylePreset = async () => {
    if (!presetTitle.trim()) return;
    setBusy('save_preset');
    setError(null);
    try {
      const colors = comp
        ? Array.from(new Set(comp.scenes.map((s) => String((s.flat_vector_scene as Record<string, unknown> | undefined)?.colorKey || 'NAVY'))))
        : ['NAVY', 'YELLOW', 'CORAL_RED', 'ROYAL_BLUE', 'MINT_GREEN', 'ORANGE', 'PURPLE', 'CYAN'];
      const typos = comp
        ? Array.from(new Set(comp.scenes.map((s) => String((s.flat_vector_scene as Record<string, unknown> | undefined)?.typographyStyle || 'WordReveal'))))
        : ['WordReveal', 'SlideIn', 'PopAnimation', 'WordByWordHighlight'];
      await api.saveFlatVectorStylePreset(projectId, {
        title: presetTitle.trim(),
        description: presetDesc.trim(),
        color_presets: colors,
        typography_presets: typos,
        asset_collection: [motifAsset, 'CityBuildings', 'RailwayTrack', 'Characters', 'Computer', 'Stars', 'Moon'],
        approve_immediately: true,
      });
      await loadCatalog();
      onSuccess(`Đã lưu phong cách "${presetTitle.trim()}" vào Bộ nhớ Sáng tạo (Creative Memory).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu Style Preset.');
    } finally {
      setBusy(null);
    }
  };

  const handleExecuteDualExport = async () => {
    if (!renderHorizontal && !renderVertical && !renderPreviewFirst) {
      setError('Hãy chọn ít nhất một định dạng xuất video.');
      return;
    }
    setBusy('export');
    setError(null);
    try {
      // Save latest edits first if loaded
      if (comp) {
        await api.saveRemotionComposition(projectId, {
          production_mode: 'FLAT_VECTOR_MUSIC_VIDEO',
          aspect_ratio: previewAspect,
          fps: 30,
          composition: comp,
        });
      }
      const res = await api.renderFlatVectorDualAspect(projectId, {
        title: projectTitle,
        fps: 30,
        render_preview_first: renderPreviewFirst,
        render_horizontal_16_9: renderHorizontal,
        render_vertical_9_16: renderVertical,
        style_blueprint_id: selectedStyleId || null,
      });
      setExportResult(res);
      await onRefresh();
      onSuccess('Đã render thực tế MV Hoạt Hình Phẳng (MP4 H.264/AAC). Kiểm tra kết quả ngay bên dưới hoặc trong Thư viện video.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Render MV Hoạt Hình Phẳng thất bại.');
    } finally {
      setBusy(null);
    }
  };

  if (loading || !catalog) {
    return <LoadingCard label="Đang tải Studio MV Hoạt Hình Phẳng (M10.3)..." />;
  }

  const activeLyricLines = Array.isArray(activeFv.lyricLines)
    ? (activeFv.lyricLines as Array<{ text: string; start_sec?: number; end_sec?: number }>)
    : [];
  const activeObjKinds = new Set(
    (Array.isArray(activeFv.objects) ? (activeFv.objects as Array<Record<string, unknown>>) : []).map((o) =>
      String(o.kind || ''),
    ),
  );

  return (
    <div className="flex flex-col gap-5">
      {/* Header Banner */}
      <Panel className="p-5 flex flex-wrap items-center justify-between gap-4 border-primary/40">
        <div className="flex flex-col gap-1.5 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="primary">M10.3 · FLAT_VECTOR_MUSIC_VIDEO</Badge>
            <Badge tone="success">100% Pure SVG + Remotion · 0 USD API</Badge>
            <Badge tone="secondary">Tối ưu Intel UHD 730 · 16 GB RAM</Badge>
          </div>
          <h2 className="font-headline text-headline-md text-on-surface">
            Studio MV Hoạt Hình Phẳng &amp; Chữ Động Tiếng Việt
          </h2>
          <p className="font-body text-body-md text-on-surface-muted">
            Chế độ sản xuất MV ca nhạc độc lập: hình minh họa vector 2D phẳng, bảng màu khối thay đổi theo đoạn nhạc, chữ động cỡ lớn 30–65% khung hình và bố cục thích ứng riêng cho cả 16:9 (1920×1080) lẫn 9:16 (1080×1920).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Chọn phong cách đã lưu từ Creative Memory"
            value={selectedStyleId}
            onChange={(e) => setSelectedStyleId(e.target.value)}
            className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
          >
            <option value="">Phong cách mặc định (8 khối màu)</option>
            {catalog.saved_style_presets.map((sp) => (
              <option key={sp.id} value={sp.id}>
                ★ {sp.title} (v{sp.version_no})
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={busy !== null}
            onClick={() => handleGenerateComposition(previewAspect)}
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90 disabled:opacity-50"
          >
            <Icon name="auto_awesome" className="text-[18px]" />
            <span>{busy === 'generate' ? 'Đang khởi tạo...' : comp ? 'Tạo lại MV tự động' : 'Khởi tạo MV Hoạt Hình'}</span>
          </button>

          {comp && (
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleSaveChanges}
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-elevated border border-border hover:border-primary text-on-surface font-label text-label-md"
            >
              <Icon name="save" className="text-[17px]" />
              <span>{busy === 'save' ? 'Đang lưu...' : 'Lưu chỉnh sửa'}</span>
            </button>
          )}
        </div>
      </Panel>

      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* Sub-navigation covering all 8 dedicated Vietnamese modules */}
      <Panel className="p-2 flex flex-wrap items-center gap-1.5">
        {(
          [
            ['scenes', 'Trình chỉnh sửa phân cảnh', 'view_quilt'],
            ['assets', 'Thư viện hình minh họa (14 SVG)', 'category'],
            ['lyrics', 'Trình chỉnh sửa lời bài hát', 'lyrics'],
            ['timeline', 'Trình chỉnh sửa timeline & beat', 'graphic_eq'],
            ['typography', 'Trình thiết kế chữ động', 'title'],
            ['overview', 'Bộ nhớ phong cách (Style Memory)', 'palette'],
            ['export', 'Xuất video (16:9 & 9:16)', 'movie'],
          ] as const
        ).map(([id, label, icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSubTab(id)}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded font-label text-label-sm transition-colors ${
              subTab === id
                ? 'bg-primary text-on-primary'
                : 'text-on-surface-muted hover:text-on-surface hover:bg-elevated'
            }`}
          >
            <Icon name={icon} className="text-[16px]" />
            <span>{label}</span>
          </button>
        ))}
      </Panel>

      {/* Main Split Workspace: Left Controls + Right Live Remotion Preview */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* LEFT COLUMN (7 cols): Active Studio Editor */}
        <div className="xl:col-span-7 flex flex-col gap-4">
          {!comp && subTab !== 'overview' && subTab !== 'export' ? (
            <Panel className="p-6 flex flex-col items-center text-center gap-3">
              <Icon name="animation" className="text-[42px] text-primary" />
              <h3 className="font-headline text-title-lg text-on-surface">
                Dự án chưa khởi tạo cấu hình MV Hoạt Hình Phẳng
              </h3>
              <p className="font-body text-body-md text-on-surface-muted max-w-lg">
                Nhấn nút bên dưới để AI tự động sắp xếp 9 phân cảnh màu khối phẳng, chữ động tiếng Việt cỡ lớn và motif đoàn tàu sáng tạo cho dự án này (không làm ảnh hưởng các chế độ Cinematic AI / Narration / Three.js hiện có).
              </p>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleGenerateComposition('16:9')}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="auto_awesome" className="text-[18px]" />
                <span>Khởi tạo MV Hoạt Hình Phẳng ngay</span>
              </button>
            </Panel>
          ) : (
            <>
              {/* Scene Selector Strip when comp exists */}
              {comp && comp.scenes.length > 0 && subTab !== 'overview' && subTab !== 'export' && (
                <Panel className="p-3">
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-label text-label-sm text-on-surface-muted">
                      DANH SÁCH PHÂN CẢNH ({comp.scenes.length} cảnh · {comp.scenes.reduce((a, s) => a + s.duration_sec, 0).toFixed(0)}s)
                    </span>
                    <Badge tone="neutral">Motif: {motifAsset}</Badge>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {comp.scenes.map((sc, idx) => {
                      const ck = String((sc.flat_vector_scene as Record<string, unknown> | undefined)?.colorKey || 'NAVY');
                      const col = catalog.colors.find((c) => c.key === ck);
                      const isSel = idx === selectedSceneIdx;
                      return (
                        <button
                          key={sc.scene_id}
                          type="button"
                          onClick={() => setSelectedSceneIdx(idx)}
                          className={`flex items-center gap-2 px-3 py-1.5 rounded border font-label text-label-sm transition-all ${
                            isSel
                              ? 'border-primary bg-primary/15 text-on-surface'
                              : 'border-border bg-elevated text-on-surface-muted hover:text-on-surface'
                          }`}
                        >
                          <span
                            className="w-3 h-3 rounded-full border border-white/40"
                            style={{ backgroundColor: col?.bg ?? '#2146C7' }}
                          />
                          <span>{sc.scene_code}</span>
                          <span className="text-[11px] opacity-75">{sc.duration_sec}s</span>
                        </button>
                      );
                    })}
                  </div>
                </Panel>
              )}

              {/* SUB-TAB 1: Trình chỉnh sửa phân cảnh */}
              {subTab === 'scenes' && comp && activeScene && (
                <Panel className="p-4 flex flex-col gap-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-headline text-title-md text-on-surface">
                      Phân cảnh {activeScene.scene_code} — {activeScene.title}
                    </h3>
                    <Badge tone="secondary">{String(activeFv.musicSection || 'VERSE')}</Badge>
                  </div>

                  {/* 8 Solid Flat Color Swatches */}
                  <div className="flex flex-col gap-1.5">
                    <span className="font-label text-label-sm text-on-surface-muted">
                      Màu nền khối phẳng (8 bảng màu tương phản cao)
                    </span>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {catalog.colors.map((c) => {
                        const active = activeFv.colorKey === c.key;
                        return (
                          <button
                            key={c.key}
                            type="button"
                            onClick={() => updateActiveFlatVectorField({ colorKey: c.key })}
                            className={`flex items-center gap-2 p-2 rounded border text-left transition-all ${
                              active ? 'border-primary ring-1 ring-primary bg-elevated' : 'border-border bg-panel hover:bg-elevated'
                            }`}
                          >
                            <span
                              className="w-5 h-5 rounded shrink-0 border border-white/30"
                              style={{ backgroundColor: c.bg }}
                            />
                            <span className="font-label text-label-sm text-on-surface truncate">{c.label}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* 9 Adaptive Layouts */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Bố cục phân cảnh (9 mẫu thích ứng)</span>
                      <select
                        value={String(activeFv.layout || 'LARGE_TYPO_SMALL_ILLUS')}
                        onChange={(e) => updateActiveFlatVectorField({ layout: e.target.value })}
                        className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                      >
                        {catalog.layouts.map((l) => (
                          <option key={l.key} value={l.key}>
                            {l.label}
                          </option>
                        ))}
                      </select>
                    </label>

                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Chuyển cảnh đồ họa (8 hiệu ứng)</span>
                      <select
                        value={String(activeFv.transition || 'COLOR_TRANSFORM')}
                        onChange={(e) => updateActiveFlatVectorField({ transition: e.target.value })}
                        className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                      >
                        {catalog.transitions.map((t) => (
                          <option key={t.key} value={t.key}>
                            {t.label}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                </Panel>
              )}

              {/* SUB-TAB 2: Thư viện hình minh họa (14 SVG reusable components) */}
              {subTab === 'assets' && comp && activeScene && (
                <Panel className="p-4 flex flex-col gap-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-headline text-title-md text-on-surface">
                        Thư viện hình minh họa Flat Vector (14 thành phần SVG)
                      </h3>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        Bật hoặc tắt các đối tượng vector phẳng trong cảnh {activeScene.scene_code}. Không hardcode bố cục cố định.
                      </p>
                    </div>
                    <label className="flex items-center gap-2 text-body-sm text-on-surface-muted">
                      <span>Motif lặp:</span>
                      <select
                        value={motifAsset}
                        onChange={(e) => setMotifAsset(e.target.value)}
                        className="h-8 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm"
                      >
                        <option value="AnimatedTrain">AnimatedTrain</option>
                        <option value="Vehicles">Vehicles</option>
                        <option value="Characters">Characters</option>
                      </select>
                    </label>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {catalog.assets.map((a) => {
                      const enabled = activeObjKinds.has(a.kind);
                      return (
                        <button
                          key={a.kind}
                          type="button"
                          onClick={() => handleToggleAssetInScene(a.kind)}
                          className={`p-2.5 rounded border text-left flex flex-col gap-1 transition-all ${
                            enabled
                              ? 'border-primary bg-primary/15 text-on-surface'
                              : 'border-border bg-elevated text-on-surface-muted hover:text-on-surface'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="font-code text-[12px] text-primary">{a.kind}</span>
                            {enabled && <Badge tone="success">Đang dùng</Badge>}
                          </div>
                          <span className="font-body text-body-sm">{a.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </Panel>
              )}

              {/* SUB-TAB 3: Trình chỉnh sửa lời bài hát */}
              {subTab === 'lyrics' && comp && activeScene && (
                <Panel className="p-4 flex flex-col gap-3">
                  <div className="flex items-center justify-between">
                    <h3 className="font-headline text-title-md text-on-surface">
                      Trình chỉnh sửa lời bài hát — {activeScene.scene_code}
                    </h3>
                    <Badge tone="warning">Nguyên bản · Không sao chép lời có bản quyền</Badge>
                  </div>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Nhãn đoạn nhạc (Intro / Verse / Pre-Chorus / Chorus / Bridge / Outro)</span>
                    <input
                      type="text"
                      value={String(activeFv.sectionBadge || activeScene.title)}
                      onChange={(e) => updateActiveFlatVectorField({ sectionBadge: e.target.value })}
                      className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                    />
                  </label>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">
                      Các câu lời hát trong phân cảnh này (mỗi dòng là 1 nhịp chữ động lớn)
                    </span>
                    <textarea
                      rows={4}
                      value={activeLyricLines.map((l) => l.text).join('\n')}
                      onChange={(e) => {
                        const lines = e.target.value
                          .split('\n')
                          .map((ln) => ln.trim())
                          .filter(Boolean)
                          .map((text) => ({ text }));
                        updateActiveFlatVectorField({
                          lyricLines: lines,
                          primaryText: lines[0]?.text ?? activeScene.title,
                        });
                      }}
                      className="p-3 rounded bg-elevated border border-border text-on-surface font-body text-body-md"
                    />
                  </label>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">
                      Từ khóa nhấn mạnh (phân cách bằng dấu phẩy)
                    </span>
                    <input
                      type="text"
                      value={Array.isArray(activeFv.highlightWords) ? (activeFv.highlightWords as string[]).join(', ') : ''}
                      onChange={(e) =>
                        updateActiveFlatVectorField({
                          highlightWords: e.target.value
                            .split(',')
                            .map((w) => w.trim())
                            .filter(Boolean),
                        })
                      }
                      className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                    />
                  </label>
                </Panel>
              )}

              {/* SUB-TAB 4: Trình chỉnh sửa timeline & beat */}
              {subTab === 'timeline' && comp && activeScene && (
                <Panel className="p-4 flex flex-col gap-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-headline text-title-md text-on-surface">
                      Timeline âm nhạc &amp; Nguồn gốc mốc thời gian
                    </h3>
                    <Badge
                      tone={
                        comp.music_sync?.timing_source === 'PROVIDER_SYNCED'
                          ? 'success'
                          : comp.music_sync?.timing_source === 'USER_EDITED'
                            ? 'primary'
                            : 'warning'
                      }
                    >
                      Provenance: {comp.music_sync?.timing_source || 'AUDIO_ANALYSIS_DRAFT'}
                    </Badge>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Nhịp BPM</span>
                      <input
                        type="number"
                        min={60}
                        max={200}
                        value={bpmInput}
                        onChange={(e) => {
                          const v = Number(e.target.value) || 120;
                          setBpmInput(v);
                          setComp({
                            ...comp,
                            music_sync: {
                              ...(comp.music_sync ?? { enabled: true }),
                              enabled: true,
                              bpm: v,
                              timing_source: 'USER_EDITED',
                            },
                          });
                        }}
                        className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-code text-body-sm"
                      />
                    </label>

                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">
                        Thời lượng cảnh {activeScene.scene_code} (giây)
                      </span>
                      <input
                        type="number"
                        min={2}
                        max={25}
                        step={0.5}
                        value={activeScene.duration_sec}
                        onChange={(e) => {
                          const dur = Math.max(2, Math.min(25, Number(e.target.value) || 8));
                          setComp({
                            ...comp,
                            scenes: comp.scenes.map((sc, i) =>
                              i === selectedSceneIdx ? { ...sc, duration_sec: dur } : sc,
                            ),
                            music_sync: {
                              ...(comp.music_sync ?? { enabled: true }),
                              enabled: true,
                              timing_source: 'USER_EDITED',
                            },
                          });
                        }}
                        className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-code text-body-sm"
                      />
                    </label>

                    <div className="p-2.5 rounded bg-elevated border border-border flex flex-col justify-center">
                      <span className="font-label text-[11px] text-on-surface-muted">BEAT MARKERS</span>
                      <span className="font-code text-title-md text-secondary">
                        {comp.music_sync?.beat_markers_sec?.length ?? 0} nhịp
                      </span>
                    </div>
                  </div>
                </Panel>
              )}

              {/* SUB-TAB 5: Trình thiết kế chữ động (11 kinetic typography components) */}
              {subTab === 'typography' && comp && activeScene && (
                <Panel className="p-4 flex flex-col gap-4">
                  <h3 className="font-headline text-title-md text-on-surface">
                    Trình thiết kế Chữ Động Tiếng Việt (11 hiệu ứng Kinetic)
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {catalog.typography_styles.map((ts) => {
                      const active = activeFv.typographyStyle === ts.key;
                      return (
                        <button
                          key={ts.key}
                          type="button"
                          onClick={() => updateActiveFlatVectorField({ typographyStyle: ts.key })}
                          className={`p-2.5 rounded border text-left flex flex-col gap-0.5 ${
                            active
                              ? 'border-primary bg-primary/15 text-on-surface'
                              : 'border-border bg-elevated text-on-surface-muted hover:text-on-surface'
                          }`}
                        >
                          <span className="font-code text-[12px] text-primary">{ts.key}</span>
                          <span className="font-body text-body-sm">{ts.label}</span>
                        </button>
                      );
                    })}
                  </div>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">
                      Tỉ lệ vùng chữ trên khung hình: <strong>{Number(activeFv.textAreaPct ?? 46)}%</strong> (khuyến nghị 30–65%)
                    </span>
                    <input
                      type="range"
                      min={30}
                      max={65}
                      value={Number(activeFv.textAreaPct ?? 46)}
                      onChange={(e) => updateActiveFlatVectorField({ textAreaPct: Number(e.target.value) })}
                      className="accent-primary"
                    />
                  </label>
                </Panel>
              )}

              {/* SUB-TAB 6: Bộ nhớ phong cách (Creative Memory / Style Memory) */}
              {subTab === 'overview' && (
                <Panel className="p-4 flex flex-col gap-4">
                  <h3 className="font-headline text-title-md text-on-surface">
                    Lưu phong cách vào Bộ nhớ Sáng tạo (Style Memory)
                  </h3>
                  <p className="font-body text-body-sm text-on-surface-muted">
                    Lưu bảng màu, kiểu chữ động, tập hình minh họa SVG, mẫu phân cảnh và thiết lập đồng bộ beat thành Style Blueprint tái sử dụng cho các MV tương lai.
                  </p>
                  <input
                    type="text"
                    value={presetTitle}
                    onChange={(e) => setPresetTitle(e.target.value)}
                    placeholder="Tên bộ phong cách..."
                    className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                  />
                  <textarea
                    rows={2}
                    value={presetDesc}
                    onChange={(e) => setPresetDesc(e.target.value)}
                    className="p-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
                  />
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={handleSaveStylePreset}
                    className="self-start inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
                  >
                    <Icon name="bookmark_added" className="text-[18px]" />
                    <span>{busy === 'save_preset' ? 'Đang lưu...' : 'Lưu Style Preset mới'}</span>
                  </button>

                  {catalog.saved_style_presets.length > 0 && (
                    <div className="flex flex-col gap-2 pt-2 border-t border-border">
                      <span className="font-label text-label-sm text-on-surface-muted">
                        CÁC PHONG CÁCH FLAT VECTOR ĐÃ LƯU ({catalog.saved_style_presets.length})
                      </span>
                      {catalog.saved_style_presets.map((sp) => (
                        <div key={sp.id} className="p-3 rounded bg-elevated border border-border flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <div className="font-label text-label-md text-on-surface">{sp.title}</div>
                            <div className="font-code text-[11px] text-on-surface-muted">
                              Màu: {sp.color_presets.join(', ')}
                            </div>
                          </div>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedStyleId(sp.id);
                              onSuccess(`Đã chọn phong cách "${sp.title}" để áp dụng khi tạo MV.`);
                            }}
                            className="px-3 py-1 rounded bg-panel border border-primary/50 text-primary font-label text-label-sm"
                          >
                            Áp dụng
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </Panel>
              )}

              {/* SUB-TAB 7: Xuất video (Dual Adaptive 1920x1080 & 1080x1920) */}
              {subTab === 'export' && (
                <Panel className="p-4 flex flex-col gap-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-headline text-title-md text-on-surface">
                      Xuất Video Thực Tế (Render Tuần Tự Tối Ưu Intel UHD 730)
                    </h3>
                    <Badge tone="success">Adaptive 16:9 + 9:16 (Không cắt xén)</Badge>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-muted">
                    Hệ thống tự động tính toán lại bố cục chữ và hình minh họa độc lập cho bản ngang <strong>1920×1080 (30 FPS)</strong> và bản dọc <strong>1080×1920 (30 FPS)</strong>, render tuần tự từng bản để giữ RAM dưới 16 GB.
                  </p>

                  <div className="flex flex-col gap-2">
                    <label className="flex items-center gap-2 font-body text-body-md text-on-surface">
                      <input
                        type="checkbox"
                        checked={renderPreviewFirst}
                        onChange={(e) => setRenderPreviewFirst(e.target.checked)}
                      />
                      <span>Tạo bản xem trước độ phân giải thấp trước (960×540 · 15 FPS)</span>
                    </label>
                    <label className="flex items-center gap-2 font-body text-body-md text-on-surface">
                      <input
                        type="checkbox"
                        checked={renderHorizontal}
                        onChange={(e) => setRenderHorizontal(e.target.checked)}
                      />
                      <span>Xuất MV Ngang YouTube — 1920×1080 · 30 FPS (H.264 / AAC)</span>
                    </label>
                    <label className="flex items-center gap-2 font-body text-body-md text-on-surface">
                      <input
                        type="checkbox"
                        checked={renderVertical}
                        onChange={(e) => setRenderVertical(e.target.checked)}
                      />
                      <span>Xuất Video Dọc TikTok / Shorts — 1080×1920 · 30 FPS (bố cục thích ứng riêng)</span>
                    </label>
                  </div>

                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={handleExecuteDualExport}
                    className="self-start inline-flex items-center gap-2 h-10 px-5 rounded bg-success text-bg font-label text-label-lg hover:opacity-90 disabled:opacity-50"
                  >
                    <Icon name="movie" className="text-[19px]" />
                    <span>{busy === 'export' ? 'Đang render MP4 bằng Remotion...' : 'Bắt đầu xuất MP4 thực tế'}</span>
                  </button>

                  {exportResult && (
                    <div className="p-3 rounded bg-elevated border border-success/40 flex flex-col gap-2">
                      <div className="flex items-center justify-between">
                        <span className="font-label text-label-md text-success">Đã hoàn tất xuất video thực tế!</span>
                        <Link to="/video-library" className="font-label text-label-sm text-primary hover:underline">
                          Xem trong Thư viện video →
                        </Link>
                      </div>
                      {exportResult.horizontal_16_9 && (
                        <div className="font-code text-[12px] text-on-surface">
                          • 16:9 (1920×1080): {String(exportResult.horizontal_16_9.title ?? '')} · QA: {exportResult.qa_horizontal?.overall_status ?? 'N/A'}
                        </div>
                      )}
                      {exportResult.vertical_9_16 && (
                        <div className="font-code text-[12px] text-on-surface">
                          • 9:16 (1080×1920): {String(exportResult.vertical_9_16.title ?? '')} · QA: {exportResult.qa_vertical?.overall_status ?? 'N/A'}
                        </div>
                      )}
                    </div>
                  )}
                </Panel>
              )}
            </>
          )}
        </div>

        {/* RIGHT COLUMN (5 cols): Live Dual-Aspect Remotion Preview */}
        <Panel className="xl:col-span-5 p-4 flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-headline text-title-sm text-on-surface">Xem trước hoạt họa trực tiếp</span>
            <div className="flex items-center gap-1 bg-elevated p-1 rounded border border-border">
              <button
                type="button"
                onClick={() => setPreviewAspect('16:9')}
                className={`px-2.5 py-1 rounded font-label text-label-sm ${
                  previewAspect === '16:9' ? 'bg-primary text-on-primary' : 'text-on-surface-muted'
                }`}
              >
                Ngang 16:9
              </button>
              <button
                type="button"
                onClick={() => setPreviewAspect('9:16')}
                className={`px-2.5 py-1 rounded font-label text-label-sm ${
                  previewAspect === '9:16' ? 'bg-primary text-on-primary' : 'text-on-surface-muted'
                }`}
              >
                Dọc 9:16
              </button>
            </div>
          </div>

          {previewProps ? (
            <div
              className="w-full rounded overflow-hidden border border-border bg-black flex justify-center"
              style={{ maxHeight: previewAspect === '9:16' ? 560 : 340 }}
            >
              <Player
                component={AIContentStudioVideo as unknown as React.ComponentType<Record<string, unknown>>}
                inputProps={previewProps as unknown as Record<string, unknown>}
                durationInFrames={totalFrames}
                compositionWidth={previewProps.width}
                compositionHeight={previewProps.height}
                fps={previewProps.fps}
                controls
                loop
                style={{
                  width: previewAspect === '9:16' ? 'auto' : '100%',
                  height: previewAspect === '9:16' ? 540 : 'auto',
                  aspectRatio: previewAspect === '16:9' ? '16 / 9' : '9 / 16',
                }}
              />
            </div>
          ) : (
            <div className="h-64 rounded bg-elevated border border-dashed border-border flex flex-col items-center justify-center text-on-surface-muted gap-2">
              <Icon name="smart_display" className="text-[36px]" />
              <span className="font-body text-body-sm">Nhấn "Khởi tạo MV Hoạt Hình" để xem trước hoạt họa</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between text-[12px] font-code text-on-surface-muted">
            <span>{previewAspect === '16:9' ? '1920×1080 · 30 FPS' : '1080×1920 · 30 FPS'}</span>
            <span>{comp ? `${comp.scenes.length} phân cảnh · ${(totalFrames / 30).toFixed(1)}s` : 'Chưa khởi tạo'}</span>
          </div>
        </Panel>
      </div>
    </div>
  );
}
