import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import {
  Badge,
  EmptyState,
  ErrorBanner,
  Icon,
  LoadingCard,
  Panel,
} from '../components/ui/Primitives';
import type {
  ProjectListItem,
  VisualCandidateItem,
  VisualWorkspaceData,
} from '../types/api';

const ASPECT_RATIOS = ['16:9', '9:16', '1:1', '4:3', '3:4'];
const CANDIDATE_COUNTS = [1, 2, 3, 4];

type CandidateFilter = 'ALL' | 'SCENE' | 'SELECTED' | 'FAVORITE' | 'REJECTED';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function VisualStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [workspace, setWorkspace] = useState<VisualWorkspaceData | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string>('');

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingWorkspace, setLoadingWorkspace] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Generation config form
  const [prompt, setPrompt] = useState('');
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [numCandidates, setNumCandidates] = useState<number>(2);
  const [styleHint, setStyleHint] = useState('');
  const [selectedRefIds, setSelectedRefIds] = useState<string[]>([]);
  const [includeLockedBibles, setIncludeLockedBibles] = useState(true);
  const [confirmGeneration, setConfirmGeneration] = useState(false);

  // Preview, Filter & Compare mode
  const [candFilter, setCandFilter] = useState<CandidateFilter>('ALL');
  const [activeCandidateId, setActiveCandidateId] = useState<string | null>(null);
  const [compareMode, setCompareMode] = useState(false);
  const [compareRightId, setCompareRightId] = useState<string | null>(null);
  const [attachSceneTarget, setAttachSceneTarget] = useState<string>('');
  const [attachBibleTarget, setAttachBibleTarget] = useState<string>('');

  // Upload standalone reference image
  const refUploadInputRef = useRef<HTMLInputElement | null>(null);
  const [refUploadLabel, setRefUploadLabel] = useState('');

  const handleApiError = (err: unknown, fallback: string) => {
    if (err instanceof ApiClientError) {
      setErrorBanner({ message: err.message, detail: err.detail });
    } else {
      setErrorBanner({ message: err instanceof Error ? err.message : fallback });
    }
  };

  const loadWorkspace = async (projectId: string, preferredSceneId?: string | null) => {
    setLoadingWorkspace(true);
    setErrorBanner(null);
    try {
      const data = await api.getVisualWorkspace(projectId);
      setWorkspace(data);
      setAspectRatio(data.project_aspect_ratio || '16:9');

      const matchedScene =
        (preferredSceneId ? data.scenes.find((s) => s.id === preferredSceneId) : null) ??
        data.scenes[0] ??
        null;
      const sid = matchedScene?.id ?? '';
      setSelectedSceneId(sid);
      setAttachSceneTarget(sid);
      if (matchedScene?.image_prompt) {
        setPrompt(matchedScene.image_prompt);
      } else if (matchedScene?.visual_description) {
        setPrompt(matchedScene.visual_description);
      } else {
        setPrompt('');
      }

      const firstCand = data.candidates[0] ?? null;
      setActiveCandidateId(firstCand?.id ?? null);
      setCompareRightId(data.candidates[1]?.id ?? firstCand?.id ?? null);
    } catch (err) {
      handleApiError(err, 'Không thể tải không gian Studio hình ảnh.');
    } finally {
      setLoadingWorkspace(false);
    }
  };

  useEffect(() => {
    let active = true;
    (async () => {
      setLoadingProjects(true);
      try {
        const list = await api.listProjects();
        if (!active) return;
        setProjects(list);
        const paramPid = searchParams.get('projectId');
        const paramSid = searchParams.get('sceneId');
        const initialPid =
          (paramPid && list.some((p) => p.id === paramPid) ? paramPid : list[0]?.id) ?? '';
        setSelectedProjectId(initialPid);
        if (initialPid) {
          await loadWorkspace(initialPid, paramSid);
        }
      } catch (err) {
        if (active) handleApiError(err, 'Không thể tải danh sách dự án.');
      } finally {
        if (active) setLoadingProjects(false);
      }
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectedScene = useMemo(() => {
    if (!workspace || !selectedSceneId) return null;
    return workspace.scenes.find((s) => s.id === selectedSceneId) ?? null;
  }, [workspace, selectedSceneId]);

  const lockedBiblesCount = useMemo(
    () => workspace?.bibles.filter((b) => b.locked).length ?? 0,
    [workspace],
  );

  const filteredCandidates = useMemo(() => {
    if (!workspace) return [];
    return workspace.candidates.filter((c) => {
      if (candFilter === 'SCENE') return selectedSceneId ? c.scene_id === selectedSceneId : true;
      if (candFilter === 'SELECTED') return c.status === 'SELECTED';
      if (candFilter === 'FAVORITE') return c.is_favorite;
      if (candFilter === 'REJECTED') return c.status === 'REJECTED';
      return c.status !== 'REJECTED';
    });
  }, [workspace, candFilter, selectedSceneId]);

  const activeCandidate: VisualCandidateItem | null = useMemo(() => {
    if (!workspace) return null;
    return (
      workspace.candidates.find((c) => c.id === activeCandidateId) ??
      filteredCandidates[0] ??
      workspace.candidates[0] ??
      null
    );
  }, [workspace, activeCandidateId, filteredCandidates]);

  const compareRightCandidate: VisualCandidateItem | null = useMemo(() => {
    if (!workspace || !compareRightId) return null;
    return workspace.candidates.find((c) => c.id === compareRightId) ?? null;
  }, [workspace, compareRightId]);

  const handleSelectProject = async (pid: string) => {
    setSelectedProjectId(pid);
    setSelectedRefIds([]);
    setConfirmGeneration(false);
    setSuccessMsg(null);
    setSearchParams(pid ? { projectId: pid } : {});
    if (pid) {
      await loadWorkspace(pid, null);
    } else {
      setWorkspace(null);
    }
  };

  const handleSelectScene = (sid: string) => {
    setSelectedSceneId(sid);
    setAttachSceneTarget(sid);
    if (selectedProjectId) {
      setSearchParams(sid ? { projectId: selectedProjectId, sceneId: sid } : { projectId: selectedProjectId });
    }
    const sc = workspace?.scenes.find((s) => s.id === sid);
    if (sc && (sc.image_prompt || sc.visual_description)) {
      setPrompt(sc.image_prompt || sc.visual_description);
    }
  };

  const toggleReferenceAsset = (assetId: string) => {
    setSelectedRefIds((prev) =>
      prev.includes(assetId) ? prev.filter((id) => id !== assetId) : [...prev, assetId],
    );
  };

  const handleUploadReferenceFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !selectedProjectId) return;
    setBusyAction('upload_ref');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const uploaded = await api.uploadVisualReference(
        selectedProjectId,
        file,
        refUploadLabel.trim() || undefined,
      );
      setRefUploadLabel('');
      setSelectedRefIds((prev) =>
        prev.includes(uploaded.asset_id) ? prev : [uploaded.asset_id, ...prev],
      );
      const refreshed = await api.getVisualWorkspace(selectedProjectId);
      setWorkspace(refreshed);
      setSuccessMsg(`Đã tải lên ảnh tham chiếu "${uploaded.label}".`);
    } catch (err) {
      handleApiError(err, 'Không thể tải lên ảnh tham chiếu.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateImages = async () => {
    if (!selectedProjectId || !prompt.trim()) return;
    if (!confirmGeneration) {
      setErrorBanner({
        message: 'Vui lòng đánh dấu ô xác nhận chi phí & gửi yêu cầu trước khi tạo ảnh.',
      });
      return;
    }
    setBusyAction('generate');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const batch = await api.generateVisuals(selectedProjectId, {
        prompt: prompt.trim(),
        scene_id: selectedSceneId || null,
        aspect_ratio: aspectRatio,
        num_candidates: numCandidates,
        style_hint: styleHint.trim() || null,
        reference_asset_ids: selectedRefIds,
        include_locked_bibles: includeLockedBibles,
        confirm_generation: true,
      });
      setConfirmGeneration(false);
      const refreshed = await api.getVisualWorkspace(selectedProjectId);
      setWorkspace(refreshed);
      if (batch.candidates[0]) {
        setActiveCandidateId(batch.candidates[0].id);
        setCompareRightId(batch.candidates[1]?.id ?? batch.candidates[0].id);
      }
      setSuccessMsg(
        `Đã tạo thành công ${batch.candidates.length} ứng viên hình ảnh (${batch.model}). Hãy chọn ảnh tốt nhất để gắn vào phân cảnh.`,
      );
    } catch (err) {
      handleApiError(err, 'Không thể tạo hình ảnh từ nhà cung cấp.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleUpdateCandidate = async (
    candidate: VisualCandidateItem,
    patch: {
      status?: 'CANDIDATE' | 'SELECTED' | 'REJECTED';
      is_favorite?: boolean;
      attach_to_scene_id?: string | null;
      attach_to_bible_id?: string | null;
    },
    successNote: string,
  ) => {
    if (!selectedProjectId) return;
    setBusyAction(`cand_${candidate.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      await api.updateVisualCandidate(selectedProjectId, candidate.id, patch);
      const refreshed = await api.getVisualWorkspace(selectedProjectId);
      setWorkspace(refreshed);
      setSuccessMsg(successNote);
    } catch (err) {
      handleApiError(err, 'Không thể cập nhật trạng thái ứng viên hình ảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteCandidate = async (candidate: VisualCandidateItem) => {
    if (!selectedProjectId) return;
    setBusyAction(`del_${candidate.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      await api.deleteVisualCandidate(selectedProjectId, candidate.id);
      const refreshed = await api.getVisualWorkspace(selectedProjectId);
      setWorkspace(refreshed);
      if (activeCandidateId === candidate.id) {
        setActiveCandidateId(refreshed.candidates[0]?.id ?? null);
      }
      setSuccessMsg('Đã xóa ứng viên hình ảnh.');
    } catch (err) {
      handleApiError(err, 'Không thể xóa ứng viên hình ảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleApproveVisuals = async () => {
    if (!selectedProjectId) return;
    setBusyAction('approve_visuals');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.approveVisuals(
        selectedProjectId,
        'Phê duyệt bộ khung hình tại Studio hình ảnh.',
      );
      setWorkspace(updated);
      setSuccessMsg('Đã duyệt bộ khung hình chủ đạo cho dự án (VISUAL_APPROVED).');
    } catch (err) {
      handleApiError(err, 'Không thể phê duyệt bộ hình ảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const selectedScenesWithImageCount = useMemo(
    () => workspace?.scenes.filter((s) => Boolean(s.selected_image_asset_id)).length ?? 0,
    [workspace],
  );

  return (
    <div className="flex flex-col gap-gutter-xl">
      <input
        ref={refUploadInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="hidden"
        onChange={handleUploadReferenceFile}
      />

      {/* Top Page Header */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-headline text-headline-lg text-on-surface">Studio hình ảnh</h1>
            {workspace && (
              <>
                <Badge tone={workspace.provider_configured ? 'success' : 'warning'}>
                  {workspace.provider_configured
                    ? `Gemini Image sẵn sàng · ${workspace.provider_model}`
                    : 'Chưa cấu hình GEMINI_API_KEY'}
                </Badge>
                <Badge tone="neutral" mono>
                  {selectedScenesWithImageCount}/{workspace.scenes.length} cảnh đã có ảnh
                </Badge>
              </>
            )}
          </div>
          <p className="font-body text-body-md text-on-surface-muted">
            Tạo nhiều ứng viên khung hình từ prompt & ảnh tham chiếu, so sánh trực quan và gắn ảnh tốt nhất vào phân cảnh.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Chọn dự án hình ảnh"
            value={selectedProjectId}
            onChange={(e) => handleSelectProject(e.target.value)}
            disabled={loadingProjects}
            className="h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-md min-w-[220px]"
          >
            {projects.length === 0 && <option value="">Chưa có dự án nào</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.aspect_ratio})
              </option>
            ))}
          </select>

          {workspace && (
            <>
              <Link
                to={`/storyboard-studio?projectId=${workspace.project_id}`}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
              >
                <Icon name="view_carousel" className="text-[17px]" />
                <span>Về Phân cảnh</span>
              </Link>

              <Link
                to={`/generation-center?tab=flow_bridge&projectId=${workspace.project_id}`}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90"
              >
                <Icon name="move_up" className="text-[17px]" />
                <span>Google Flow Bridge</span>
              </Link>

              <button
                type="button"
                onClick={() => refUploadInputRef.current?.click()}
                disabled={busyAction !== null}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
              >
                <Icon name="upload" className="text-[17px]" />
                <span>{busyAction === 'upload_ref' ? 'Đang tải...' : 'Tải ảnh tham chiếu'}</span>
              </button>

              <button
                type="button"
                onClick={handleApproveVisuals}
                disabled={busyAction !== null || selectedScenesWithImageCount === 0}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-success text-on-success font-label text-label-lg hover:opacity-90 disabled:opacity-40"
              >
                <Icon name="verified" className="text-[17px]" />
                <span>Duyệt hình ảnh</span>
              </button>
            </>
          )}
        </div>
      </section>

      {errorBanner && (
        <ErrorBanner
          message={errorBanner.message}
          detail={errorBanner.detail}
          onRetry={() => setErrorBanner(null)}
        />
      )}

      {successMsg && (
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-md bg-success-container border border-success/40 text-on-success-container font-body text-body-md">
          <div className="flex items-center gap-2">
            <Icon name="check_circle" className="text-success text-[18px]" />
            <span>{successMsg}</span>
          </div>
          {workspace && (
            <Link
              to={`/storyboard-studio?projectId=${workspace.project_id}`}
              className="inline-flex items-center gap-1 font-label text-label-md text-success hover:underline"
            >
              <span>Kiểm tra trên Studio phân cảnh</span>
              <Icon name="arrow_forward" className="text-[15px]" />
            </Link>
          )}
        </div>
      )}

      {loadingProjects || loadingWorkspace ? (
        <LoadingCard label="Đang tải Studio hình ảnh..." />
      ) : !selectedProjectId || !workspace ? (
        <EmptyState
          icon="auto_awesome"
          title="Chưa có dự án nào để tạo hình ảnh"
          description="Hãy tạo dự án và phân cảnh trước khi tạo khung hình chủ đạo tại Studio hình ảnh."
          action={
            <Link
              to="/storyboard-studio"
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
            >
              <Icon name="view_carousel" className="text-[18px]" />
              <span>Mở Studio phân cảnh</span>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-12 gap-gutter-xl items-start">
          {/* Left 8 Columns: Preview / Compare Canvas, Candidate Strip, Reference Gallery */}
          <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-lg">
            {/* Main Preview / Compare Stage */}
            <Panel className="p-4 flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Icon name="photo_library" className="text-primary text-[19px]" />
                  <h2 className="font-headline text-title-lg text-on-surface">
                    {compareMode ? 'So sánh đối chiếu 2 ứng viên' : 'Khung xem trước hình ảnh'}
                  </h2>
                  {activeCandidate && !compareMode && (
                    <Badge
                      tone={
                        activeCandidate.status === 'SELECTED'
                          ? 'success'
                          : activeCandidate.status === 'REJECTED'
                            ? 'error'
                            : 'neutral'
                      }
                    >
                      {activeCandidate.status === 'SELECTED'
                        ? `Đã chọn${activeCandidate.scene_code ? ` · ${activeCandidate.scene_code}` : ''}`
                        : activeCandidate.status === 'REJECTED'
                          ? 'Đã loại bỏ'
                          : 'Ứng viên'}
                    </Badge>
                  )}
                </div>

                {workspace.candidates.length >= 2 && (
                  <button
                    type="button"
                    onClick={() => setCompareMode((v) => !v)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1 rounded border font-label text-label-md ${
                      compareMode
                        ? 'bg-primary-container text-on-primary-container border-primary'
                        : 'bg-elevated text-on-surface border-border hover:border-primary'
                    }`}
                  >
                    <Icon name="compare" className="text-[16px]" />
                    <span>{compareMode ? 'Thoát so sánh' : 'So sánh 2 ảnh'}</span>
                  </button>
                )}
              </div>

              {!activeCandidate ? (
                <div className="aspect-video rounded-md bg-background border border-dashed border-border flex flex-col items-center justify-center gap-2 text-center px-6">
                  <Icon name="auto_awesome" className="text-[36px] text-primary opacity-60" />
                  <h3 className="font-headline text-title-md text-on-surface">
                    Chưa có ứng viên hình ảnh nào được tạo cho dự án này
                  </h3>
                  <p className="font-body text-body-sm text-on-surface-muted max-w-md">
                    Chọn phân cảnh ở cột phải, kiểm tra prompt & ảnh tham chiếu, xác nhận gửi yêu cầu và nhấn <strong>Tạo hình ảnh</strong>.
                  </p>
                </div>
              ) : compareMode ? (
                /* Side-by-side comparison */
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {[
                    {
                      label: 'Ảnh Trái (A)',
                      cand: activeCandidate,
                      onChange: (id: string) => setActiveCandidateId(id),
                    },
                    {
                      label: 'Ảnh Phải (B)',
                      cand: compareRightCandidate ?? activeCandidate,
                      onChange: (id: string) => setCompareRightId(id),
                    },
                  ].map(({ label, cand, onChange }) => (
                    <div
                      key={label}
                      className="rounded-md bg-background border border-border p-2.5 flex flex-col gap-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-label text-label-sm text-secondary">{label}</span>
                        <select
                          value={cand.id}
                          onChange={(e) => onChange(e.target.value)}
                          className="h-7 px-2 rounded bg-panel border border-border text-on-surface font-mono text-mono-xs max-w-[200px]"
                        >
                          {workspace.candidates.map((item, i) => (
                            <option key={item.id} value={item.id}>
                              #{workspace.candidates.length - i} · {item.scene_code ?? 'Tự do'} (
                              {item.status})
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="aspect-video rounded overflow-hidden bg-panel border border-border">
                        <img
                          src={cand.asset_url}
                          alt={cand.prompt}
                          className="w-full h-full object-contain"
                        />
                      </div>
                      <div className="flex items-center justify-between text-mono-xs font-mono text-on-surface-muted">
                        <span>
                          {cand.width && cand.height ? `${cand.width}×${cand.height}` : '—'} ·{' '}
                          {cand.model}
                        </span>
                        {attachSceneTarget && (
                          <button
                            type="button"
                            onClick={() =>
                              handleUpdateCandidate(
                                cand,
                                { attach_to_scene_id: attachSceneTarget },
                                'Đã gắn ảnh này làm khung hình chủ đạo cho phân cảnh.',
                              )
                            }
                            className="px-2.5 py-1 rounded bg-success text-on-success font-label text-label-sm"
                          >
                            Chọn ảnh này
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                /* Single Focused Preview Canvas */
                <>
                  <div className="relative aspect-video rounded-md bg-background border border-border overflow-hidden flex items-center justify-center">
                    <img
                      src={activeCandidate.asset_url}
                      alt={activeCandidate.prompt}
                      className="max-w-full max-h-full object-contain"
                    />
                    <div className="absolute bottom-2.5 left-2.5 flex flex-wrap items-center gap-1.5">
                      <span className="px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-on-surface">
                        {activeCandidate.width && activeCandidate.height
                          ? `${activeCandidate.width}×${activeCandidate.height}`
                          : 'PNG'}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-secondary">
                        {activeCandidate.model}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-on-surface-muted">
                        {formatBytes(activeCandidate.size_bytes)}
                      </span>
                    </div>
                  </div>

                  {/* Action Bar for Focused Candidate */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {workspace.scenes.length > 0 && (
                        <>
                          <select
                            aria-label="Chọn cảnh để gắn ảnh"
                            value={attachSceneTarget}
                            onChange={(e) => setAttachSceneTarget(e.target.value)}
                            className="h-8 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                          >
                            {workspace.scenes.map((sc) => (
                              <option key={sc.id} value={sc.id}>
                                {sc.scene_code}: {sc.title}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            disabled={!attachSceneTarget || busyAction !== null}
                            onClick={() =>
                              handleUpdateCandidate(
                                activeCandidate,
                                { attach_to_scene_id: attachSceneTarget },
                                'Đã đưa ảnh vào làm khung hình chủ đạo của phân cảnh.',
                              )
                            }
                            className="h-8 px-3 inline-flex items-center gap-1.5 rounded bg-success text-on-success font-label text-label-md hover:opacity-90 disabled:opacity-40"
                          >
                            <Icon name="check_circle" className="text-[16px]" />
                            <span>Đưa vào Phân cảnh</span>
                          </button>
                        </>
                      )}

                      {workspace.bibles.length > 0 && (
                        <div className="flex items-center gap-1.5">
                          <select
                            aria-label="Gắn ảnh cho hồ sơ Bible"
                            value={attachBibleTarget}
                            onChange={(e) => setAttachBibleTarget(e.target.value)}
                            className="h-8 px-2 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                          >
                            <option value="">Gắn vào Bible...</option>
                            {workspace.bibles.map((b) => (
                              <option key={b.id} value={b.id}>
                                {b.name}
                              </option>
                            ))}
                          </select>
                          {attachBibleTarget && (
                            <button
                              type="button"
                              disabled={busyAction !== null}
                              onClick={() =>
                                handleUpdateCandidate(
                                  activeCandidate,
                                  { attach_to_bible_id: attachBibleTarget },
                                  'Đã gắn ảnh làm ảnh tham chiếu cho hồ sơ Bible.',
                                )
                              }
                              className="h-8 px-2.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-sm"
                            >
                              Gắn
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          handleUpdateCandidate(
                            activeCandidate,
                            { is_favorite: !activeCandidate.is_favorite },
                            activeCandidate.is_favorite
                              ? 'Đã bỏ đánh dấu yêu thích.'
                              : 'Đã đánh dấu ảnh yêu thích.',
                          )
                        }
                        className={`h-8 px-2.5 inline-flex items-center gap-1 rounded border font-label text-label-sm ${
                          activeCandidate.is_favorite
                            ? 'bg-[#36270B] text-[#F6C86E] border-warning/50'
                            : 'bg-elevated text-on-surface-muted border-border hover:text-on-surface'
                        }`}
                      >
                        <Icon
                          name="star"
                          filled={activeCandidate.is_favorite}
                          className="text-[16px]"
                        />
                        <span>Yêu thích</span>
                      </button>

                      <button
                        type="button"
                        onClick={() =>
                          handleUpdateCandidate(
                            activeCandidate,
                            {
                              status:
                                activeCandidate.status === 'REJECTED' ? 'CANDIDATE' : 'REJECTED',
                            },
                            activeCandidate.status === 'REJECTED'
                              ? 'Đã khôi phục ứng viên.'
                              : 'Đã đánh dấu loại bỏ ứng viên.',
                          )
                        }
                        className="h-8 px-2.5 inline-flex items-center gap-1 rounded bg-elevated border border-border hover:border-error text-on-surface-muted hover:text-error font-label text-label-sm"
                      >
                        <Icon name="block" className="text-[15px]" />
                        <span>{activeCandidate.status === 'REJECTED' ? 'Khôi phục' : 'Loại bỏ'}</span>
                      </button>

                      <a
                        href={activeCandidate.asset_url}
                        download={`visual_${activeCandidate.id.slice(0, 8)}.png`}
                        className="h-8 px-2.5 inline-flex items-center gap-1 rounded bg-elevated border border-border hover:border-secondary text-on-surface font-label text-label-sm"
                      >
                        <Icon name="download" className="text-[15px]" />
                        <span>Tải về</span>
                      </a>

                      <button
                        type="button"
                        title="Xóa vĩnh viễn ứng viên"
                        onClick={() => handleDeleteCandidate(activeCandidate)}
                        className="h-8 px-2 inline-flex items-center rounded bg-elevated border border-border hover:border-error text-on-surface-muted hover:text-error"
                      >
                        <Icon name="delete" className="text-[15px]" />
                      </button>
                    </div>
                  </div>

                  {/* Prompt details */}
                  <div className="p-3 rounded bg-background border border-border flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted uppercase">
                      Prompt đã sử dụng
                    </span>
                    <p className="font-mono text-mono-xs text-on-surface whitespace-pre-wrap">
                      {activeCandidate.prompt}
                    </p>
                  </div>
                </>
              )}
            </Panel>

            {/* Candidate Strip / Grid */}
            <Panel className="p-4 flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-headline text-title-md text-on-surface">
                  Danh sách ứng viên hình ảnh ({workspace.candidates.length})
                </h2>
                <div className="flex flex-wrap items-center gap-1">
                  {(
                    [
                      ['ALL', 'Đang hoạt động'],
                      ['SCENE', selectedScene ? `Cảnh ${selectedScene.scene_code}` : 'Theo cảnh'],
                      ['SELECTED', 'Đã chọn'],
                      ['FAVORITE', 'Yêu thích'],
                      ['REJECTED', 'Đã loại'],
                    ] as const
                  ).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setCandFilter(key)}
                      className={`px-2.5 py-1 rounded font-label text-label-sm ${
                        candFilter === key
                          ? 'bg-primary-container text-on-primary-container border border-primary/40'
                          : 'text-on-surface-muted hover:bg-elevated'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {filteredCandidates.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted py-4 text-center">
                  Không có ứng viên hình ảnh nào trong mục này.
                </p>
              ) : (
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                  {filteredCandidates.map((cand) => {
                    const focused = cand.id === activeCandidate?.id;
                    return (
                      <button
                        key={cand.id}
                        type="button"
                        onClick={() => setActiveCandidateId(cand.id)}
                        className={`group rounded-md overflow-hidden bg-background border text-left transition-colors flex flex-col ${
                          focused
                            ? 'border-primary ring-1 ring-primary/50'
                            : 'border-border hover:border-primary/50'
                        }`}
                      >
                        <div className="relative aspect-video bg-panel overflow-hidden">
                          <img
                            src={cand.asset_url}
                            alt={cand.prompt}
                            className="w-full h-full object-cover"
                          />
                          {cand.status === 'SELECTED' && (
                            <span className="absolute top-1.5 right-1.5 px-1.5 py-0.5 rounded bg-success text-on-success font-label text-[10px] font-semibold">
                              Đã chọn
                            </span>
                          )}
                          {cand.is_favorite && (
                            <span className="absolute top-1.5 left-1.5 text-[#F6C86E]">
                              <Icon name="star" filled className="text-[16px]" />
                            </span>
                          )}
                        </div>
                        <div className="p-2 flex items-center justify-between gap-1">
                          <span className="font-mono text-mono-xs text-secondary truncate">
                            {cand.scene_code ?? 'Tự do'}
                          </span>
                          <span className="font-mono text-[11px] text-on-surface-muted">
                            {cand.width && cand.height ? `${cand.width}×${cand.height}` : ''}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </Panel>

            {/* Reference Assets & Bible Gallery */}
            <Panel className="p-4 flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-title-md text-on-surface">
                    Kho ảnh tham chiếu & Hồ sơ Bible ({workspace.reference_assets.length})
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-muted">
                    Chọn các ảnh bên dưới để đính kèm trực tiếp vào yêu cầu tạo ảnh (giữ nhất quán nhân vật, màu sắc và bối cảnh).
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder="Nhãn ảnh mới (tùy chọn)"
                    value={refUploadLabel}
                    onChange={(e) => setRefUploadLabel(e.target.value)}
                    className="h-8 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm w-44"
                  />
                  <button
                    type="button"
                    onClick={() => refUploadInputRef.current?.click()}
                    disabled={busyAction !== null}
                    className="h-8 px-3 inline-flex items-center gap-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                  >
                    <Icon name="add_photo_alternate" className="text-[15px]" />
                    <span>Tải lên</span>
                  </button>
                </div>
              </div>

              {workspace.reference_assets.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted py-3">
                  Chưa có ảnh tham chiếu nào trong dự án. Hãy tải lên ảnh moodboard, nhân vật hoặc bối cảnh ở trên.
                </p>
              ) : (
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                  {workspace.reference_assets.map((ref) => {
                    const checked = selectedRefIds.includes(ref.asset_id);
                    return (
                      <button
                        key={ref.asset_id}
                        type="button"
                        onClick={() => toggleReferenceAsset(ref.asset_id)}
                        className={`rounded-md overflow-hidden bg-background border text-left transition-colors flex flex-col ${
                          checked ? 'border-secondary ring-1 ring-secondary/50' : 'border-border'
                        }`}
                      >
                        <div className="relative aspect-video bg-panel overflow-hidden">
                          <img
                            src={ref.url}
                            alt={ref.label}
                            className="w-full h-full object-cover"
                          />
                          <div className="absolute top-1.5 right-1.5">
                            <span
                              className={`inline-flex items-center justify-center w-5 h-5 rounded-sm border ${
                                checked
                                  ? 'bg-secondary text-on-secondary border-secondary'
                                  : 'bg-background/80 border-border text-transparent'
                              }`}
                            >
                              <Icon name="check" className="text-[14px]" />
                            </span>
                          </div>
                        </div>
                        <div className="p-2 flex flex-col gap-0.5">
                          <span className="font-label text-label-sm text-on-surface truncate">
                            {ref.label}
                          </span>
                          <span className="font-body text-[11px] text-on-surface-muted">
                            {ref.source_kind === 'BIBLE_REFERENCE'
                              ? `Bible · ${ref.bible_type ?? ''}`
                              : 'Ảnh tham chiếu dự án'}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </Panel>
          </div>

          {/* Right 4 Columns: Sticky Generation Config & History */}
          <aside className="col-span-12 xl:col-span-4 xl:sticky xl:top-[72px] flex flex-col gap-gutter-lg">
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2 pb-3 border-b border-border">
                <div className="flex items-center gap-2">
                  <Icon name="tune" className="text-primary text-[19px]" />
                  <h2 className="font-headline text-title-lg text-on-surface">
                    Cấu hình tạo ảnh
                  </h2>
                </div>
                <Badge tone="neutral" mono>
                  {workspace.provider_model}
                </Badge>
              </div>

              {!workspace.provider_configured && (
                <div className="p-3 rounded bg-[#36270B] border border-warning/40 text-[#F6C86E] font-body text-body-sm flex flex-col gap-1.5">
                  <span>
                    Chưa cấu hình <code>GEMINI_API_KEY</code> ở backend. Không thể gửi yêu cầu tạo ảnh thật.
                  </span>
                  <Link to="/ai-providers" className="font-label text-label-md underline">
                    Kiểm tra trang Nhà cung cấp AI →
                  </Link>
                </div>
              )}

              {/* Target Scene Selector */}
              <div className="flex flex-col gap-1">
                <label className="font-label text-label-sm text-on-surface-muted">
                  Gắn với phân cảnh (tùy chọn)
                </label>
                <select
                  value={selectedSceneId}
                  onChange={(e) => handleSelectScene(e.target.value)}
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
                >
                  <option value="">Tự do (chưa gắn phân cảnh cụ thể)</option>
                  {workspace.scenes.map((sc) => (
                    <option key={sc.id} value={sc.id}>
                      {sc.scene_code} — {sc.title}
                    </option>
                  ))}
                </select>
              </div>

              {/* Image Prompt */}
              <div className="flex flex-col gap-1">
                <div className="flex items-center justify-between">
                  <label className="font-label text-label-sm text-secondary">
                    Prompt tạo hình ảnh
                  </label>
                  {selectedScene && (selectedScene.image_prompt || selectedScene.visual_description) && (
                    <button
                      type="button"
                      onClick={() =>
                        setPrompt(selectedScene.image_prompt || selectedScene.visual_description)
                      }
                      className="font-label text-label-sm text-primary hover:underline"
                    >
                      Nạp từ {selectedScene.scene_code}
                    </button>
                  )}
                </div>
                <textarea
                  rows={5}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="Mô tả chi tiết khung hình (chủ thể, góc máy, ánh sáng, bố cục, chất liệu)..."
                  className="p-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs resize-y focus:outline-none focus:border-primary"
                />
              </div>

              {/* Aspect Ratio */}
              <div className="flex flex-col gap-1.5">
                <label className="font-label text-label-sm text-on-surface-muted">
                  Tỷ lệ khung hình
                </label>
                <div className="grid grid-cols-5 gap-1.5">
                  {ASPECT_RATIOS.map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setAspectRatio(r)}
                      className={`h-8 rounded border font-mono text-mono-xs transition-colors ${
                        aspectRatio === r
                          ? 'bg-primary-container text-on-primary-container border-primary'
                          : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                      }`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </div>

              {/* Candidate Count (Default 2, Max 4) */}
              <div className="flex flex-col gap-1.5">
                <label className="font-label text-label-sm text-on-surface-muted">
                  Số ứng viên mỗi lượt (mặc định 2, tối đa 4)
                </label>
                <div className="grid grid-cols-4 gap-1.5">
                  {CANDIDATE_COUNTS.map((cnt) => (
                    <button
                      key={cnt}
                      type="button"
                      onClick={() => setNumCandidates(cnt)}
                      className={`h-8 rounded border font-mono text-mono-sm transition-colors ${
                        numCandidates === cnt
                          ? 'bg-secondary-container text-on-secondary-container border-secondary'
                          : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                      }`}
                    >
                      {cnt} ảnh
                    </button>
                  ))}
                </div>
              </div>

              {/* Style Hint */}
              <div className="flex flex-col gap-1">
                <label className="font-label text-label-sm text-on-surface-muted">
                  Gợi ý phong cách (Style hint — tùy chọn)
                </label>
                <input
                  type="text"
                  value={styleHint}
                  onChange={(e) => setStyleHint(e.target.value)}
                  placeholder="VD: Cinematic documentary, low-key obsidian lighting..."
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                />
              </div>

              {/* Consistency Controls */}
              <div className="p-3 rounded bg-background border border-border flex flex-col gap-2">
                <label className="inline-flex items-center gap-2 cursor-pointer font-body text-body-sm text-on-surface">
                  <input
                    type="checkbox"
                    checked={includeLockedBibles}
                    onChange={(e) => setIncludeLockedBibles(e.target.checked)}
                    className="accent-primary"
                  />
                  <span>
                    Tự đính kèm hồ sơ Bible đang khóa ({lockedBiblesCount} hồ sơ)
                  </span>
                </label>
                <div className="flex items-center justify-between font-body text-body-sm text-on-surface-muted">
                  <span>Ảnh tham chiếu đã chọn thủ công:</span>
                  <Badge tone={selectedRefIds.length > 0 ? 'secondary' : 'neutral'} mono>
                    {selectedRefIds.length} ảnh
                  </Badge>
                </div>
              </div>

              {/* Cost Transparency & Explicit Confirmation */}
              <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-2">
                <div className="flex items-start gap-2 font-body text-body-sm text-on-surface-muted">
                  <Icon name="payments" className="text-secondary text-[16px] mt-0.5 shrink-0" />
                  <span>{workspace.pricing_notice}</span>
                </div>
                <label className="inline-flex items-start gap-2 cursor-pointer font-label text-label-sm text-on-surface pt-1">
                  <input
                    type="checkbox"
                    checked={confirmGeneration}
                    onChange={(e) => setConfirmGeneration(e.target.checked)}
                    className="accent-primary mt-0.5"
                  />
                  <span>
                    Xác nhận tạo {numCandidates} ứng viên ảnh ({aspectRatio}) qua {workspace.provider_model}.
                  </span>
                </label>
              </div>

              <button
                type="button"
                onClick={handleGenerateImages}
                disabled={
                  busyAction !== null ||
                  !workspace.provider_configured ||
                  !prompt.trim() ||
                  !confirmGeneration
                }
                className="w-full h-10 inline-flex items-center justify-center gap-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40 transition-opacity"
              >
                <Icon name="auto_awesome" className="text-[19px]" />
                <span>
                  {busyAction === 'generate'
                    ? `Đang tạo ${numCandidates} hình ảnh...`
                    : `Tạo ${numCandidates} hình ảnh`}
                </span>
              </button>
            </Panel>

            {/* Real Generation History Panel */}
            <Panel className="p-4 flex flex-col gap-2.5">
              <div className="flex items-center justify-between">
                <span className="font-headline text-title-md text-on-surface">
                  Lịch sử tạo ảnh gần đây
                </span>
                <span className="font-mono text-mono-xs text-on-surface-muted">
                  {workspace.candidates.length} tệp
                </span>
              </div>
              {workspace.candidates.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted">
                  Chưa có lượt tạo ảnh nào được lưu trong CSDL.
                </p>
              ) : (
                <div className="flex flex-col gap-2 max-h-64 overflow-y-auto pr-1">
                  {workspace.candidates.slice(0, 8).map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setActiveCandidateId(item.id);
                        setCompareMode(false);
                      }}
                      className="p-2 rounded bg-background border border-border hover:border-primary flex items-center gap-2.5 text-left"
                    >
                      <img
                        src={item.asset_url}
                        alt=""
                        className="w-12 h-8 rounded object-cover shrink-0 border border-border"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-mono-xs text-secondary truncate">
                            {item.scene_code ?? 'Tự do'} · {item.model}
                          </span>
                          {item.status === 'SELECTED' && (
                            <Icon name="check_circle" className="text-success text-[14px] shrink-0" />
                          )}
                        </div>
                        <p className="font-body text-body-sm text-on-surface-muted truncate">
                          {item.prompt}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </Panel>
          </aside>
        </div>
      )}
    </div>
  );
}
