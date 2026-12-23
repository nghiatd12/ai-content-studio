import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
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
  BibleType,
  ProjectBibleItem,
  ProjectListItem,
  SceneItem,
  StoryboardDetail,
} from '../types/api';

function formatSec(totalSec: number): string {
  const safe = Math.max(0, Math.floor(totalSec));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

const BIBLE_TYPE_SHORT: Record<string, string> = {
  CHARACTER: 'Nhân vật',
  LOCATION: 'Bối cảnh',
  VISUAL: 'Thị giác',
};

const SHOT_TYPE_SUGGESTIONS = [
  'Cận cảnh (Close-up)',
  'Cận cảnh Macro',
  'Trung cảnh (Medium Shot)',
  'Trung cận (Medium Close-up)',
  'Toàn cảnh (Wide Shot)',
  'Toàn cảnh thiết lập (Establishing)',
  'Đồ họa 3D / Minh họa',
];

const CAMERA_ANGLE_SUGGESTIONS = [
  'Ngang tầm mắt (Eye-level)',
  'Góc thấp (Low Angle)',
  'Góc cao (High Angle)',
  'Từ trên xuống (Top-down)',
  'Qua vai (Over-the-shoulder)',
];

const CAMERA_MOVEMENT_SUGGESTIONS = [
  'Tĩnh (Static)',
  'Push-in chậm',
  'Dolly lùi chậm',
  'Pan ngang mượt',
  'Tracking theo chủ thể',
  'Orbit xoay nhẹ',
];

type SceneFilter = 'ALL' | 'APPROVED' | 'DRAFT' | 'HAS_IMAGE';

export function StoryboardStudioPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [storyboard, setStoryboard] = useState<StoryboardDetail | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [filter, setFilter] = useState<SceneFilter>('ALL');

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingBoard, setLoadingBoard] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Generate dialog panel
  const [showGenerateBox, setShowGenerateBox] = useState(false);
  const [preserveApproved, setPreserveApproved] = useState(true);
  const [targetSceneCount, setTargetSceneCount] = useState<string>('');
  const [visualDirection, setVisualDirection] = useState('');
  const [autoCreateBibles, setAutoCreateBibles] = useState(true);

  // Version dropdown
  const [showVersions, setShowVersions] = useState(false);

  // Bible drawer toggle + new bible form
  const [showBibles, setShowBibles] = useState(false);
  const [newBibleType, setNewBibleType] = useState<BibleType>('CHARACTER');
  const [newBibleName, setNewBibleName] = useState('');
  const [newBibleDesc, setNewBibleDesc] = useState('');
  const [newBibleKeywords, setNewBibleKeywords] = useState('');
  const [newBibleLocked] = useState(true);
  const bibleFileInputRef = useRef<HTMLInputElement | null>(null);
  const [uploadingBibleId, setUploadingBibleId] = useState<string | null>(null);

  // Inspector edit form state
  const [draft, setDraft] = useState({
    title: '',
    duration_sec: 8,
    narration_text: '',
    visual_description: '',
    shot_type: 'Trung cảnh (Medium Shot)',
    camera_angle: 'Ngang tầm mắt (Eye-level)',
    camera_movement: 'Tĩnh (Static)',
    subject_movement: '',
    lighting: '',
    composition: '',
    mood: '',
    image_prompt: '',
    video_prompt: '',
  });
  const [isDirty, setIsDirty] = useState(false);

  const selectedScene: SceneItem | null = useMemo(() => {
    if (!storyboard || !selectedSceneId) return null;
    return storyboard.scenes.find((s) => s.id === selectedSceneId) ?? null;
  }, [storyboard, selectedSceneId]);

  const filteredScenes = useMemo(() => {
    if (!storyboard) return [];
    return storyboard.scenes.filter((sc) => {
      if (filter === 'APPROVED') return sc.approval_status === 'APPROVED';
      if (filter === 'DRAFT') return sc.approval_status !== 'APPROVED';
      if (filter === 'HAS_IMAGE') return Boolean(sc.selected_image_asset_id);
      return true;
    });
  }, [storyboard, filter]);

  const syncDraftFromScene = (scene: SceneItem | null) => {
    if (!scene) {
      setIsDirty(false);
      return;
    }
    setDraft({
      title: scene.title,
      duration_sec: scene.duration_sec,
      narration_text: scene.narration_text,
      visual_description: scene.visual_description,
      shot_type: scene.shot_type,
      camera_angle: scene.camera_angle,
      camera_movement: scene.camera_movement,
      subject_movement: scene.subject_movement,
      lighting: scene.lighting,
      composition: scene.composition,
      mood: scene.mood,
      image_prompt: scene.image_prompt,
      video_prompt: scene.video_prompt,
    });
    setIsDirty(false);
  };

  const handleApiError = (err: unknown, fallback: string) => {
    if (err instanceof ApiClientError) {
      setErrorBanner({ message: err.message, detail: err.detail });
    } else {
      setErrorBanner({ message: err instanceof Error ? err.message : fallback });
    }
  };

  const loadStoryboard = async (projectId: string, preferredSceneId?: string | null) => {
    setLoadingBoard(true);
    setErrorBanner(null);
    try {
      const data = await api.getStoryboard(projectId);
      setStoryboard(data);
      const nextScene =
        (preferredSceneId ? data.scenes.find((s) => s.id === preferredSceneId) : null) ??
        data.scenes[0] ??
        null;
      setSelectedSceneId(nextScene?.id ?? null);
      syncDraftFromScene(nextScene);
    } catch (err) {
      handleApiError(err, 'Không thể tải dữ liệu phân cảnh của dự án.');
    } finally {
      setLoadingBoard(false);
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
          await loadStoryboard(initialPid, paramSid);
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

  const handleSelectProject = async (pid: string) => {
    setSelectedProjectId(pid);
    setSearchParams(pid ? { projectId: pid } : {});
    setSuccessMsg(null);
    if (pid) {
      await loadStoryboard(pid, null);
    } else {
      setStoryboard(null);
      setSelectedSceneId(null);
    }
  };

  const handleSelectScene = (scene: SceneItem) => {
    setSelectedSceneId(scene.id);
    syncDraftFromScene(scene);
    setSuccessMsg(null);
  };

  const applyBoardUpdate = (updated: StoryboardDetail, keepSceneId?: string | null) => {
    setStoryboard(updated);
    const target =
      (keepSceneId ? updated.scenes.find((s) => s.id === keepSceneId) : null) ??
      updated.scenes[0] ??
      null;
    setSelectedSceneId(target?.id ?? null);
    syncDraftFromScene(target);
  };

  const handleGenerateFromScript = async () => {
    if (!selectedProjectId) return;
    setBusyAction('generate');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const parsedCount = targetSceneCount.trim() ? Number(targetSceneCount) : undefined;
      const updated = await api.generateStoryboard(selectedProjectId, {
        preserve_approved: preserveApproved,
        target_scene_count: parsedCount && !Number.isNaN(parsedCount) ? parsedCount : undefined,
        visual_direction: visualDirection.trim() || undefined,
        auto_create_bibles: autoCreateBibles,
      });
      applyBoardUpdate(updated, selectedSceneId);
      setShowGenerateBox(false);
      setSuccessMsg(
        `Đã tạo phân cảnh phiên bản v${updated.current_version_no} (${updated.scenes.length} cảnh, tổng ${formatSec(updated.total_duration_sec)}).`,
      );
    } catch (err) {
      handleApiError(err, 'Không thể tạo phân cảnh từ kịch bản.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleAddScene = async () => {
    if (!selectedProjectId) return;
    setBusyAction('add_scene');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const nextNum = (storyboard?.scenes.length ?? 0) + 1;
      const updated = await api.addScene(selectedProjectId, {
        title: `Cảnh mới #${nextNum}`,
        duration_sec: 8,
        narration_text: '',
        visual_description: '',
        shot_type: 'Trung cảnh (Medium Shot)',
        camera_angle: 'Ngang tầm mắt (Eye-level)',
        camera_movement: 'Tĩnh (Static)',
        insert_after_scene_id: selectedSceneId,
      });
      const newlyAdded =
        selectedSceneId
          ? updated.scenes[
              Math.min(
                updated.scenes.length - 1,
                updated.scenes.findIndex((s) => s.id === selectedSceneId) + 1,
              )
            ]
          : updated.scenes[updated.scenes.length - 1];
      applyBoardUpdate(updated, newlyAdded?.id ?? null);
      setSuccessMsg(`Đã thêm phân cảnh mới (${newlyAdded?.scene_code ?? ''}).`);
    } catch (err) {
      handleApiError(err, 'Không thể thêm phân cảnh mới.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveScene = async () => {
    if (!selectedProjectId || !selectedScene) return;
    setBusyAction('save_scene');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.updateScene(selectedProjectId, selectedScene.id, {
        ...draft,
        duration_sec: Math.max(1, Number(draft.duration_sec) || 1),
      });
      applyBoardUpdate(updated, selectedScene.id);
      setSuccessMsg(`Đã lưu thay đổi cho ${selectedScene.scene_code}.`);
    } catch (err) {
      handleApiError(err, 'Không thể lưu chỉnh sửa phân cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleApproveOrUnlockScene = async (scene: SceneItem) => {
    if (!selectedProjectId) return;
    setBusyAction(`lock_${scene.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated =
        scene.approval_status === 'APPROVED'
          ? await api.unlockScene(selectedProjectId, scene.id)
          : await api.approveScene(selectedProjectId, scene.id);
      applyBoardUpdate(updated, scene.id);
      setSuccessMsg(
        scene.approval_status === 'APPROVED'
          ? `Đã mở khóa ${scene.scene_code} để chỉnh sửa.`
          : `Đã duyệt & khóa bảo vệ ${scene.scene_code}.`,
      );
    } catch (err) {
      handleApiError(err, 'Không thể cập nhật trạng thái duyệt của cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteScene = async (scene: SceneItem) => {
    if (!selectedProjectId) return;
    setBusyAction(`del_${scene.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.deleteScene(selectedProjectId, scene.id);
      applyBoardUpdate(updated, null);
      setSuccessMsg(`Đã xóa ${scene.scene_code}.`);
    } catch (err) {
      handleApiError(err, 'Không thể xóa phân cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleMoveScene = async (sceneId: string, direction: -1 | 1) => {
    if (!selectedProjectId || !storyboard) return;
    const ids = storyboard.scenes.map((s) => s.id);
    const idx = ids.indexOf(sceneId);
    const targetIdx = idx + direction;
    if (idx < 0 || targetIdx < 0 || targetIdx >= ids.length) return;
    const swapped = [...ids];
    [swapped[idx], swapped[targetIdx]] = [swapped[targetIdx], swapped[idx]];
    setBusyAction(`move_${sceneId}`);
    setErrorBanner(null);
    try {
      const updated = await api.reorderScenes(selectedProjectId, swapped);
      applyBoardUpdate(updated, sceneId);
    } catch (err) {
      handleApiError(err, 'Không thể sắp xếp lại thứ tự cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleSplitScene = async (scene: SceneItem) => {
    if (!selectedProjectId) return;
    setBusyAction(`split_${scene.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.splitScene(selectedProjectId, scene.id);
      applyBoardUpdate(updated, scene.id);
      setSuccessMsg(`Đã tách ${scene.scene_code} thành 2 phân cảnh nối tiếp.`);
    } catch (err) {
      handleApiError(err, 'Không thể tách cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleMergeWithNext = async (scene: SceneItem) => {
    if (!selectedProjectId || !storyboard) return;
    const idx = storyboard.scenes.findIndex((s) => s.id === scene.id);
    if (idx < 0 || idx >= storyboard.scenes.length - 1) return;
    const nextScene = storyboard.scenes[idx + 1];
    setBusyAction(`merge_${scene.id}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.mergeScenes(selectedProjectId, scene.id, nextScene.id);
      applyBoardUpdate(updated, scene.id);
      setSuccessMsg(`Đã gộp ${scene.scene_code} và ${nextScene.scene_code}.`);
    } catch (err) {
      handleApiError(err, 'Không thể gộp hai phân cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleApproveAllStoryboard = async () => {
    if (!selectedProjectId) return;
    setBusyAction('approve_all');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.approveStoryboard(
        selectedProjectId,
        'Phê duyệt toàn bộ phân cảnh tại Studio phân cảnh.',
      );
      applyBoardUpdate(updated, selectedSceneId);
      setSuccessMsg(
        `Đã duyệt toàn bộ ${updated.scenes.length} phân cảnh (v${updated.current_version_no}). Dự án sẵn sàng chuyển sang Studio hình ảnh.`,
      );
    } catch (err) {
      handleApiError(err, 'Không thể duyệt toàn bộ phân cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRestoreVersion = async (versionNo: number) => {
    if (!selectedProjectId) return;
    setBusyAction(`restore_${versionNo}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.restoreStoryboardVersion(selectedProjectId, versionNo);
      applyBoardUpdate(updated, null);
      setShowVersions(false);
      setSuccessMsg(
        `Đã khôi phục phân cảnh từ phiên bản v${versionNo} (tạo bản v${updated.current_version_no}).`,
      );
    } catch (err) {
      handleApiError(err, 'Không thể khôi phục phiên bản phân cảnh.');
    } finally {
      setBusyAction(null);
    }
  };

  // --- Bible Actions ---

  const handleCreateBible = async () => {
    if (!selectedProjectId || !newBibleName.trim()) return;
    setBusyAction('create_bible');
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      await api.createBible(selectedProjectId, {
        bible_type: newBibleType,
        name: newBibleName.trim(),
        description: newBibleDesc.trim(),
        attributes_json: newBibleKeywords.trim()
          ? { prompt_keywords: newBibleKeywords.trim() }
          : {},
        locked: newBibleLocked,
      });
      setNewBibleName('');
      setNewBibleDesc('');
      setNewBibleKeywords('');
      await loadStoryboard(selectedProjectId, selectedSceneId);
      setSuccessMsg('Đã thêm hồ sơ nhất quán (Bible) cho dự án.');
    } catch (err) {
      handleApiError(err, 'Không thể tạo hồ sơ Bible.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleToggleBibleLock = async (bible: ProjectBibleItem) => {
    if (!selectedProjectId) return;
    setBusyAction(`bible_lock_${bible.id}`);
    setErrorBanner(null);
    try {
      await api.updateBible(selectedProjectId, bible.id, { locked: !bible.locked });
      await loadStoryboard(selectedProjectId, selectedSceneId);
    } catch (err) {
      handleApiError(err, 'Không thể cập nhật trạng thái khóa của hồ sơ Bible.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteBible = async (bibleId: string) => {
    if (!selectedProjectId) return;
    setBusyAction(`bible_del_${bibleId}`);
    setErrorBanner(null);
    try {
      await api.deleteBible(selectedProjectId, bibleId);
      await loadStoryboard(selectedProjectId, selectedSceneId);
    } catch (err) {
      handleApiError(err, 'Không thể xóa hồ sơ Bible.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleTriggerBibleUpload = (bibleId: string) => {
    setUploadingBibleId(bibleId);
    bibleFileInputRef.current?.click();
  };

  const handleBibleFileSelected = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !selectedProjectId || !uploadingBibleId) return;
    setBusyAction(`bible_img_${uploadingBibleId}`);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      await api.uploadBibleReferenceImage(selectedProjectId, uploadingBibleId, file);
      await loadStoryboard(selectedProjectId, selectedSceneId);
      setSuccessMsg('Đã tải ảnh tham chiếu cho hồ sơ Bible.');
    } catch (err) {
      handleApiError(err, 'Không thể tải ảnh tham chiếu cho Bible.');
    } finally {
      setUploadingBibleId(null);
      setBusyAction(null);
    }
  };

  const isSceneLocked = selectedScene?.approval_status === 'APPROVED';

  return (
    <div className="flex flex-col gap-gutter-xl">
      <input
        ref={bibleFileInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="hidden"
        onChange={handleBibleFileSelected}
      />

      {/* Top Page Header */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-headline text-headline-lg text-on-surface">Studio phân cảnh</h1>
            {storyboard && (
              <>
                <Badge tone={storyboard.approval_status === 'APPROVED' ? 'success' : 'primary'}>
                  {storyboard.approval_status === 'APPROVED'
                    ? 'Đã duyệt phân cảnh'
                    : 'Đang biên tập phân cảnh'}
                </Badge>
                <Badge tone="neutral" mono>
                  v{storyboard.current_version_no}
                </Badge>
              </>
            )}
          </div>
          <p className="font-body text-body-md text-on-surface-muted">
            Phân rã kịch bản thành danh sách phân cảnh, kiểm soát góc máy, prompt hình/video và hồ sơ nhất quán trước khi tạo ảnh.
          </p>
        </div>

        {/* Project selector + primary actions */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Chọn dự án phân cảnh"
            value={selectedProjectId}
            onChange={(e) => handleSelectProject(e.target.value)}
            disabled={loadingProjects}
            className="h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-md min-w-[230px] focus:outline-none focus:border-primary"
          >
            {projects.length === 0 && <option value="">Chưa có dự án nào</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.aspect_ratio})
              </option>
            ))}
          </select>

          {storyboard && (
            <>
              <button
                type="button"
                onClick={() => setShowBibles((v) => !v)}
                className={`inline-flex items-center gap-1.5 h-9 px-3 rounded border font-label text-label-md transition-colors ${
                  showBibles
                    ? 'bg-secondary-container text-on-secondary-container border-secondary/50'
                    : 'bg-elevated text-on-surface border-border hover:border-secondary'
                }`}
              >
                <Icon name="auto_stories" className="text-[17px]" />
                <span>Hồ sơ Bible ({storyboard.bibles.length})</span>
              </button>

              <button
                type="button"
                onClick={() => setShowGenerateBox((v) => !v)}
                disabled={busyAction !== null || !storyboard.has_script}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40 transition-opacity"
              >
                <Icon name="auto_awesome" className="text-[17px]" />
                <span>Tạo từ kịch bản (AI)</span>
              </button>

              <button
                type="button"
                onClick={handleAddScene}
                disabled={busyAction !== null}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border text-on-surface hover:border-primary font-label text-label-md disabled:opacity-40"
              >
                <Icon name="add" className="text-[17px]" />
                <span>Thêm cảnh</span>
              </button>

              <button
                type="button"
                onClick={handleApproveAllStoryboard}
                disabled={busyAction !== null || storyboard.scenes.length === 0}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-success text-on-success font-label text-label-lg hover:opacity-90 disabled:opacity-40 transition-opacity"
              >
                <Icon name="check_circle" className="text-[17px]" />
                <span>
                  {busyAction === 'approve_all' ? 'Đang duyệt...' : 'Duyệt toàn bộ'}
                </span>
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
          {storyboard && storyboard.scenes.length > 0 && (
            <div className="flex items-center gap-3">
              <Link
                to={`/visual-studio?projectId=${storyboard.project_id}`}
                className="inline-flex items-center gap-1 font-label text-label-md text-success hover:underline"
              >
                <span>Sang Studio hình ảnh</span>
                <Icon name="arrow_forward" className="text-[15px]" />
              </Link>
              <Link
                to={`/generation-center?tab=flow_bridge&projectId=${storyboard.project_id}`}
                className="inline-flex items-center gap-1 font-label text-label-md text-secondary hover:underline"
              >
                <span>Sang Google Flow Bridge</span>
                <Icon name="open_in_new" className="text-[15px]" />
              </Link>
            </div>
          )}
        </div>
      )}

      {/* AI Storyboard Generation Panel */}
      {showGenerateBox && storyboard && (
        <Panel className="p-4 border-primary/50 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Icon name="auto_awesome" className="text-primary text-[18px]" />
              <h2 className="font-headline text-title-lg text-on-surface">
                Phân rã kịch bản thành Storyboard bằng Gemini API
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setShowGenerateBox(false)}
              className="text-on-surface-muted hover:text-on-surface"
            >
              <Icon name="close" className="text-[18px]" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-3 flex flex-col gap-1">
              <label className="font-label text-label-sm text-on-surface-muted">
                Số cảnh mục tiêu (tùy chọn)
              </label>
              <input
                type="number"
                min={2}
                max={30}
                placeholder="VD: 6 (để trống = tự động)"
                value={targetSceneCount}
                onChange={(e) => setTargetSceneCount(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
              />
            </div>

            <div className="md:col-span-6 flex flex-col gap-1">
              <label className="font-label text-label-sm text-on-surface-muted">
                Chỉ dẫn phong cách hình ảnh bổ sung (tùy chọn)
              </label>
              <input
                type="text"
                placeholder="VD: Tông tối Obsidian, cận cảnh macro, ánh sáng viền cyan..."
                value={visualDirection}
                onChange={(e) => setVisualDirection(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
              />
            </div>

            <div className="md:col-span-3 flex justify-end">
              <button
                type="button"
                onClick={handleGenerateFromScript}
                disabled={busyAction !== null}
                className="w-full h-9 inline-flex items-center justify-center gap-1.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
              >
                <Icon name="bolt" className="text-[17px]" />
                <span>{busyAction === 'generate' ? 'Đang tạo...' : 'Chạy tạo phân cảnh'}</span>
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-5 pt-1 font-body text-body-sm text-on-surface-muted">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={preserveApproved}
                onChange={(e) => setPreserveApproved(e.target.checked)}
                className="accent-primary"
              />
              <span>
                Bảo vệ cảnh đã duyệt ({storyboard.approved_scenes_count} cảnh hiện có sẽ không bị ghi đè)
              </span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoCreateBibles}
                onChange={(e) => setAutoCreateBibles(e.target.checked)}
                className="accent-primary"
              />
              <span>Tự động gợi ý Character / Location / Visual Bible nếu dự án chưa có</span>
            </label>
          </div>
        </Panel>
      )}

      {/* Collapsible Character / Location / Visual Bible Panel */}
      {showBibles && storyboard && (
        <Panel className="p-4 flex flex-col gap-4 border-secondary/40">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-headline text-title-lg text-on-surface">
                Hồ sơ nhất quán dự án (Character / Location / Visual Bible)
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">
                Các hồ sơ được <strong>Khóa nhất quán</strong> sẽ tự động đính kèm mô tả và ảnh tham chiếu khi tạo ảnh tại Studio hình ảnh.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowBibles(false)}
              className="text-on-surface-muted hover:text-on-surface"
            >
              <Icon name="close" className="text-[18px]" />
            </button>
          </div>

          {/* Add Bible Form */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 p-3 rounded bg-background border border-border">
            <select
              value={newBibleType}
              onChange={(e) => setNewBibleType(e.target.value as BibleType)}
              className="md:col-span-2 h-9 px-2.5 rounded bg-panel border border-border text-on-surface font-body text-body-sm"
            >
              <option value="CHARACTER">Nhân vật</option>
              <option value="LOCATION">Bối cảnh</option>
              <option value="VISUAL">Thị giác</option>
            </select>
            <input
              type="text"
              placeholder="Tên hồ sơ (VD: Tiến sĩ Minh / Phòng Lab)"
              value={newBibleName}
              onChange={(e) => setNewBibleName(e.target.value)}
              className="md:col-span-3 h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-sm"
            />
            <input
              type="text"
              placeholder="Mô tả chi tiết ngoại hình, trang phục, ánh sáng..."
              value={newBibleDesc}
              onChange={(e) => setNewBibleDesc(e.target.value)}
              className="md:col-span-3 h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-sm"
            />
            <input
              type="text"
              placeholder="Prompt keywords (EN)"
              value={newBibleKeywords}
              onChange={(e) => setNewBibleKeywords(e.target.value)}
              className="md:col-span-2 h-9 px-3 rounded bg-panel border border-border text-on-surface font-mono text-mono-xs"
            />
            <button
              type="button"
              onClick={handleCreateBible}
              disabled={!newBibleName.trim() || busyAction !== null}
              className="md:col-span-2 h-9 inline-flex items-center justify-center gap-1.5 rounded bg-secondary text-on-secondary font-label text-label-md hover:opacity-90 disabled:opacity-40"
            >
              <Icon name="add" className="text-[16px]" />
              <span>{busyAction === 'create_bible' ? 'Đang thêm...' : 'Thêm Bible'}</span>
            </button>
          </div>

          {storyboard.bibles.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted py-1">
              Chưa có hồ sơ Bible nào. Bạn có thể thêm thủ công ở trên hoặc bật tự gợi ý khi tạo phân cảnh từ kịch bản.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {storyboard.bibles.map((b) => (
                <div
                  key={b.id}
                  className="rounded-md bg-elevated border border-border p-3 flex flex-col gap-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-col gap-1 min-w-0">
                      <div className="flex items-center gap-1.5">
                        <Badge
                          tone={
                            b.bible_type === 'CHARACTER'
                              ? 'primary'
                              : b.bible_type === 'LOCATION'
                                ? 'secondary'
                                : 'neutral'
                          }
                        >
                          {BIBLE_TYPE_SHORT[b.bible_type] ?? b.bible_type}
                        </Badge>
                        {b.locked && <Badge tone="success">Đang khóa</Badge>}
                      </div>
                      <h3 className="font-headline text-title-md text-on-surface truncate">
                        {b.name}
                      </h3>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        title={b.locked ? 'Bỏ khóa nhất quán' : 'Khóa nhất quán cho tạo ảnh'}
                        onClick={() => handleToggleBibleLock(b)}
                        className="p-1.5 rounded hover:bg-panel text-on-surface-muted hover:text-on-surface"
                      >
                        <Icon name={b.locked ? 'lock' : 'lock_open'} className="text-[16px]" />
                      </button>
                      <button
                        type="button"
                        title="Xóa hồ sơ"
                        onClick={() => handleDeleteBible(b.id)}
                        className="p-1.5 rounded hover:bg-panel text-on-surface-muted hover:text-error"
                      >
                        <Icon name="delete" className="text-[16px]" />
                      </button>
                    </div>
                  </div>

                  {b.reference_image_url ? (
                    <div className="relative aspect-video rounded overflow-hidden bg-background border border-border">
                      <img
                        src={b.reference_image_url}
                        alt={b.name}
                        className="w-full h-full object-cover"
                      />
                    </div>
                  ) : (
                    <div className="aspect-video rounded bg-background border border-dashed border-border flex flex-col items-center justify-center gap-1 text-on-surface-muted font-body text-body-sm">
                      <Icon name="image" className="text-[20px] opacity-60" />
                      <span>Chưa có ảnh tham chiếu</span>
                    </div>
                  )}

                  <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                    {b.description || 'Chưa có mô tả chi tiết.'}
                  </p>

                  <button
                    type="button"
                    onClick={() => handleTriggerBibleUpload(b.id)}
                    disabled={busyAction !== null}
                    className="w-full h-8 inline-flex items-center justify-center gap-1.5 rounded bg-panel border border-border hover:border-secondary font-label text-label-md text-on-surface"
                  >
                    <Icon name="upload" className="text-[15px]" />
                    <span>
                      {busyAction === `bible_img_${b.id}`
                        ? 'Đang tải lên...'
                        : b.reference_image_url
                          ? 'Đổi ảnh tham chiếu'
                          : 'Tải ảnh tham chiếu'}
                    </span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* Main Content Area */}
      {loadingProjects || loadingBoard ? (
        <LoadingCard label="Đang tải Studio phân cảnh..." />
      ) : !selectedProjectId || !storyboard ? (
        <EmptyState
          icon="view_carousel"
          title="Chưa có dự án nào để dựng phân cảnh"
          description="Hãy tạo một dự án mới và hoàn thiện kịch bản tại Studio kiến thức hoặc trang Tạo từ kiến thức đã học trước khi phân rã phân cảnh."
          action={
            <Link
              to="/knowledge-studio"
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
            >
              <Icon name="menu_book" className="text-[18px]" />
              <span>Mở Studio kiến thức</span>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-12 gap-gutter-xl items-start">
          {/* Left 8 Columns: Filters, Scene Grid, Timeline Strip */}
          <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-lg">
            {/* Sub-header Filter + Metrics Bar */}
            <Panel className="px-4 py-3 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    ['ALL', `Tất cả (${storyboard.scenes.length})`],
                    ['APPROVED', `Đã duyệt (${storyboard.approved_scenes_count})`],
                    [
                      'DRAFT',
                      `Bản nháp (${storyboard.scenes.length - storyboard.approved_scenes_count})`,
                    ],
                    [
                      'HAS_IMAGE',
                      `Đã có ảnh (${storyboard.scenes.filter((s) => s.selected_image_asset_id).length})`,
                    ],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setFilter(key)}
                    className={`px-3 py-1.5 rounded font-label text-label-md transition-colors ${
                      filter === key
                        ? 'bg-primary-container text-on-primary-container border border-primary/40'
                        : 'text-on-surface-muted hover:text-on-surface hover:bg-elevated'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1.5 font-mono text-mono-sm text-on-surface-muted">
                  <Icon name="schedule" className="text-[15px] text-secondary" />
                  <span>Tổng: {formatSec(storyboard.total_duration_sec)}</span>
                </div>

                {/* Version History Dropdown */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setShowVersions((v) => !v)}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
                  >
                    <Icon name="history" className="text-[15px]" />
                    <span>Lịch sử ({storyboard.versions.length})</span>
                  </button>
                  {showVersions && (
                    <div className="absolute right-0 mt-1.5 w-80 rounded-md bg-elevated border border-border shadow-xl z-20 p-2 flex flex-col gap-1.5">
                      <div className="px-2 py-1 font-label text-label-sm text-on-surface-muted uppercase">
                        Phiên bản phân cảnh
                      </div>
                      {storyboard.versions.length === 0 ? (
                        <div className="px-2 py-2 font-body text-body-sm text-on-surface-muted">
                          Chưa có bản lưu phiên bản nào.
                        </div>
                      ) : (
                        storyboard.versions.map((ver) => (
                          <div
                            key={ver.id}
                            className="p-2 rounded bg-panel border border-border flex items-center justify-between gap-2"
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span className="font-mono text-mono-sm text-primary">
                                  v{ver.version_no}
                                </span>
                                <span className="font-body text-body-sm text-on-surface-muted">
                                  · {ver.scenes_count} cảnh
                                </span>
                              </div>
                              <p className="font-body text-body-sm text-on-surface truncate">
                                {ver.change_summary || 'Bản lưu phân cảnh'}
                              </p>
                            </div>
                            {ver.version_no !== storyboard.current_version_no && (
                              <button
                                type="button"
                                onClick={() => handleRestoreVersion(ver.version_no)}
                                disabled={busyAction !== null}
                                className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface shrink-0"
                              >
                                Khôi phục
                              </button>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>
              </div>
            </Panel>

            {/* Script Status Notice if no script yet */}
            {!storyboard.has_script && (
              <Panel className="p-4 border-warning/40 bg-[#241D0F] flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 text-[#F6C86E]">
                  <Icon name="info" className="text-[20px] shrink-0" />
                  <span className="font-body text-body-md">
                    Dự án này chưa có kịch bản. Bạn có thể tạo kịch bản tại Studio kiến thức hoặc bấm <strong>Thêm cảnh</strong> để dựng phân cảnh thủ công.
                  </span>
                </div>
                <Link
                  to={`/knowledge-studio?projectId=${storyboard.project_id}`}
                  className="font-label text-label-md text-[#F6C86E] underline"
                >
                  Mở Studio kiến thức →
                </Link>
              </Panel>
            )}

            {/* Visual Scene Cards Grid (2 Columns matching Stitch reference) */}
            {filteredScenes.length === 0 ? (
              <EmptyState
                icon="movie_filter"
                title={
                  storyboard.scenes.length === 0
                    ? 'Chưa có phân cảnh nào cho dự án này'
                    : 'Không có phân cảnh khớp bộ lọc đang chọn'
                }
                description={
                  storyboard.scenes.length === 0
                    ? 'Nhấn "Tạo từ kịch bản (AI)" để Gemini tự động phân rã kịch bản thành danh sách cảnh kèm góc máy và prompt, hoặc thêm cảnh thủ công.'
                    : 'Hãy chuyển bộ lọc về "Tất cả" để xem đầy đủ các phân cảnh hiện có.'
                }
                action={
                  storyboard.scenes.length === 0 ? (
                    <div className="flex flex-wrap items-center justify-center gap-2.5">
                      {storyboard.has_script && (
                        <button
                          type="button"
                          onClick={() => setShowGenerateBox(true)}
                          className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
                        >
                          <Icon name="auto_awesome" className="text-[18px]" />
                          <span>Tạo phân cảnh từ kịch bản (AI)</span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={handleAddScene}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-elevated border border-border text-on-surface hover:border-primary font-label text-label-lg"
                      >
                        <Icon name="add" className="text-[18px]" />
                        <span>Thêm cảnh thủ công</span>
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setFilter('ALL')}
                      className="px-4 py-2 rounded bg-elevated border border-border text-on-surface font-label text-label-md"
                    >
                      Hiển thị tất cả phân cảnh
                    </button>
                  )
                }
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
                {filteredScenes.map((scene) => {
                  const isSelected = scene.id === selectedSceneId;
                  const approved = scene.approval_status === 'APPROVED';
                  const fullIdx = storyboard.scenes.findIndex((s) => s.id === scene.id);
                  const canMoveUp = fullIdx > 0;
                  const canMoveDown = fullIdx < storyboard.scenes.length - 1;
                  const nextScene = canMoveDown ? storyboard.scenes[fullIdx + 1] : null;
                  const canMergeNext =
                    !approved && Boolean(nextScene) && nextScene?.approval_status !== 'APPROVED';

                  return (
                    <div
                      key={scene.id}
                      onClick={() => handleSelectScene(scene)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') handleSelectScene(scene);
                      }}
                      className={`rounded-md bg-panel border transition-colors overflow-hidden flex flex-col text-left cursor-pointer ${
                        isSelected
                          ? 'border-primary ring-1 ring-primary/50'
                          : 'border-border hover:border-primary/50'
                      }`}
                    >
                      {/* Keyframe Preview Area */}
                      <div className="relative aspect-video bg-background overflow-hidden border-b border-border">
                        {scene.selected_image_url ? (
                          <img
                            src={scene.selected_image_url}
                            alt={scene.title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="w-full h-full flex flex-col items-center justify-center gap-1.5 text-on-surface-muted px-4 text-center">
                            <Icon name="image" className="text-[28px] opacity-50" />
                            <span className="font-body text-body-sm">
                              Chưa có khung hình chủ đạo
                            </span>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                navigate(
                                  `/visual-studio?projectId=${storyboard.project_id}&sceneId=${scene.id}`,
                                );
                              }}
                              className="mt-1 px-2.5 py-1 rounded bg-elevated border border-border font-label text-label-sm text-secondary hover:border-secondary"
                            >
                              Tạo ảnh trong Studio hình ảnh
                            </button>
                          </div>
                        )}

                        {/* Top-left code & timecode */}
                        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5">
                          <span className="px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-on-surface">
                            {scene.scene_code}
                          </span>
                          <span className="px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-secondary">
                            {formatSec(scene.start_sec)} – {formatSec(scene.end_sec)}
                          </span>
                        </div>

                        {/* Top-right approval badge */}
                        <div className="absolute top-2.5 right-2.5">
                          <Badge tone={approved ? 'success' : 'neutral'}>
                            {approved ? 'Đã duyệt' : 'Bản nháp'}
                          </Badge>
                        </div>

                        {/* Bottom-right candidate count */}
                        {scene.candidates_count > 0 && (
                          <div className="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-background/85 font-mono text-mono-xs text-on-surface-muted">
                            {scene.candidates_count} ảnh ứng viên
                          </div>
                        )}
                      </div>

                      {/* Card Body */}
                      <div className="p-3.5 flex flex-col gap-2 flex-1">
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="font-headline text-title-md text-on-surface line-clamp-1">
                            {scene.title}
                          </h3>
                          <span className="font-mono text-mono-sm text-on-surface-muted shrink-0">
                            {scene.duration_sec}s
                          </span>
                        </div>

                        <p className="font-body text-body-sm text-on-surface-muted line-clamp-2 min-h-[36px]">
                          {scene.narration_text ||
                            scene.visual_description ||
                            'Chưa có mô tả lời thoại hoặc hình ảnh.'}
                        </p>

                        {/* Camera / Shot tags */}
                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          <Badge tone="neutral">{scene.shot_type}</Badge>
                          <Badge tone="neutral">{scene.camera_movement}</Badge>
                        </div>

                        {/* Quick Card Actions Footer */}
                        <div
                          className="mt-auto pt-2.5 border-t border-border flex items-center justify-between gap-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="flex items-center gap-0.5">
                            <button
                              type="button"
                              title="Di chuyển lên trước"
                              disabled={!canMoveUp || busyAction !== null}
                              onClick={() => handleMoveScene(scene.id, -1)}
                              className="p-1 rounded hover:bg-elevated text-on-surface-muted disabled:opacity-30"
                            >
                              <Icon name="arrow_upward" className="text-[16px]" />
                            </button>
                            <button
                              type="button"
                              title="Di chuyển xuống sau"
                              disabled={!canMoveDown || busyAction !== null}
                              onClick={() => handleMoveScene(scene.id, 1)}
                              className="p-1 rounded hover:bg-elevated text-on-surface-muted disabled:opacity-30"
                            >
                              <Icon name="arrow_downward" className="text-[16px]" />
                            </button>
                            {!approved && (
                              <button
                                type="button"
                                title="Tách đôi cảnh này"
                                disabled={busyAction !== null}
                                onClick={() => handleSplitScene(scene)}
                                className="p-1 rounded hover:bg-elevated text-on-surface-muted hover:text-secondary"
                              >
                                <Icon name="call_split" className="text-[16px]" />
                              </button>
                            )}
                            {canMergeNext && (
                              <button
                                type="button"
                                title={`Gộp với ${nextScene?.scene_code}`}
                                disabled={busyAction !== null}
                                onClick={() => handleMergeWithNext(scene)}
                                className="p-1 rounded hover:bg-elevated text-on-surface-muted hover:text-secondary"
                              >
                                <Icon name="merge" className="text-[16px]" />
                              </button>
                            )}
                          </div>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() =>
                                navigate(
                                  `/visual-studio?projectId=${storyboard.project_id}&sceneId=${scene.id}`,
                                )
                              }
                              className="px-2 py-1 rounded bg-elevated hover:border-secondary border border-border font-label text-label-sm text-secondary"
                            >
                              Studio ảnh
                            </button>
                            <button
                              type="button"
                              onClick={() => handleApproveOrUnlockScene(scene)}
                              disabled={busyAction !== null}
                              className={`px-2 py-1 rounded font-label text-label-sm border ${
                                approved
                                  ? 'bg-success-container text-on-success-container border-success/40'
                                  : 'bg-elevated text-on-surface-muted border-border hover:text-on-surface'
                              }`}
                            >
                              {approved ? 'Mở khóa' : 'Duyệt'}
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Compact Sequence Timeline Strip */}
            {storyboard.scenes.length > 0 && (
              <Panel className="p-4 flex flex-col gap-2.5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Icon name="linear_scale" className="text-secondary text-[18px]" />
                    <span className="font-headline text-title-md text-on-surface">
                      Trình tự thời gian phân cảnh (Sequence Timeline)
                    </span>
                  </div>
                  <span className="font-mono text-mono-sm text-on-surface-muted">
                    00:00 → {formatSec(storyboard.total_duration_sec)} ({storyboard.scenes.length} cảnh)
                  </span>
                </div>

                <div className="flex items-stretch gap-1.5 overflow-x-auto pb-1">
                  {storyboard.scenes.map((sc) => {
                    const ratio =
                      storyboard.total_duration_sec > 0
                        ? Math.max(8, (sc.duration_sec / storyboard.total_duration_sec) * 100)
                        : 15;
                    const active = sc.id === selectedSceneId;
                    return (
                      <button
                        key={sc.id}
                        type="button"
                        onClick={() => handleSelectScene(sc)}
                        style={{ flexBasis: `${ratio}%`, minWidth: '88px' }}
                        className={`p-2 rounded border text-left transition-colors flex flex-col gap-1 ${
                          active
                            ? 'bg-primary-container border-primary'
                            : 'bg-elevated border-border hover:border-primary/50'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-mono-xs text-on-surface">
                            {sc.scene_code}
                          </span>
                          <span className="font-mono text-mono-xs text-on-surface-muted">
                            {sc.duration_sec}s
                          </span>
                        </div>
                        <span className="font-body text-body-sm text-on-surface-muted truncate">
                          {sc.title}
                        </span>
                        <div
                          className={`h-1 rounded-full ${
                            sc.approval_status === 'APPROVED'
                              ? 'bg-success'
                              : sc.selected_image_asset_id
                                ? 'bg-secondary'
                                : 'bg-border'
                          }`}
                        />
                      </button>
                    );
                  })}
                </div>
              </Panel>
            )}
          </div>

          {/* Right 4 Columns: Sticky Scene Inspector */}
          <aside className="col-span-12 xl:col-span-4 xl:sticky xl:top-[72px]">
            <Panel className="p-gutter-xl flex flex-col gap-4">
              {!selectedScene ? (
                <div className="py-10 text-center flex flex-col items-center gap-2 text-on-surface-muted">
                  <Icon name="touch_app" className="text-[32px] text-primary opacity-70" />
                  <p className="font-headline text-title-md text-on-surface">
                    Chọn một phân cảnh để biên tập chi tiết
                  </p>
                  <p className="font-body text-body-sm">
                    Chỉnh sửa lời thoại, góc máy, ánh sáng, Image Prompt và Video Prompt tại đây.
                  </p>
                </div>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-2 pb-3 border-b border-border">
                    <div className="flex items-center gap-2">
                      <Badge tone="primary" mono>
                        {selectedScene.scene_code}
                      </Badge>
                      <span className="font-mono text-mono-sm text-on-surface-muted">
                        {formatSec(selectedScene.start_sec)} – {formatSec(selectedScene.end_sec)}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleApproveOrUnlockScene(selectedScene)}
                      disabled={busyAction !== null}
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded font-label text-label-md ${
                        isSceneLocked
                          ? 'bg-elevated border border-border text-on-surface hover:border-primary'
                          : 'bg-success text-on-success hover:opacity-90'
                      }`}
                    >
                      <Icon name={isSceneLocked ? 'lock_open' : 'verified'} className="text-[15px]" />
                      <span>{isSceneLocked ? 'Mở khóa cảnh' : 'Duyệt cảnh'}</span>
                    </button>
                  </div>

                  {isSceneLocked && (
                    <div className="p-3 rounded bg-success-container border border-success/40 flex items-start gap-2 text-on-success-container font-body text-body-sm">
                      <Icon name="lock" className="text-success text-[16px] mt-0.5 shrink-0" />
                      <span>
                        Cảnh này đã được duyệt và đang khóa bảo vệ chống ghi đè. Bấm <strong>Mở khóa cảnh</strong> nếu muốn chỉnh sửa hoặc xóa.
                      </span>
                    </div>
                  )}

                  {/* Editable Scene Fields */}
                  <div className="flex flex-col gap-3">
                    <div className="grid grid-cols-12 gap-2.5">
                      <div className="col-span-9 flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Tiêu đề phân cảnh
                        </label>
                        <input
                          type="text"
                          disabled={isSceneLocked}
                          value={draft.title}
                          onChange={(e) => {
                            setDraft({ ...draft, title: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md disabled:opacity-60"
                        />
                      </div>
                      <div className="col-span-3 flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Giây
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={300}
                          disabled={isSceneLocked}
                          value={draft.duration_sec}
                          onChange={(e) => {
                            setDraft({ ...draft, duration_sec: Number(e.target.value) });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-sm disabled:opacity-60"
                        />
                      </div>
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="font-label text-label-sm text-on-surface-muted">
                        Lời thoại / Voiceover
                      </label>
                      <textarea
                        rows={3}
                        disabled={isSceneLocked}
                        value={draft.narration_text}
                        onChange={(e) => {
                          setDraft({ ...draft, narration_text: e.target.value });
                          setIsDirty(true);
                        }}
                        className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-md resize-y disabled:opacity-60"
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="font-label text-label-sm text-on-surface-muted">
                        Mô tả hình ảnh trong khung hình
                      </label>
                      <textarea
                        rows={2}
                        disabled={isSceneLocked}
                        value={draft.visual_description}
                        onChange={(e) => {
                          setDraft({ ...draft, visual_description: e.target.value });
                          setIsDirty(true);
                        }}
                        className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-md resize-y disabled:opacity-60"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-2.5">
                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Cỡ cảnh (Shot type)
                        </label>
                        <input
                          list="shot-type-list"
                          disabled={isSceneLocked}
                          value={draft.shot_type}
                          onChange={(e) => {
                            setDraft({ ...draft, shot_type: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                        <datalist id="shot-type-list">
                          {SHOT_TYPE_SUGGESTIONS.map((item) => (
                            <option key={item} value={item} />
                          ))}
                        </datalist>
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Góc máy (Camera angle)
                        </label>
                        <input
                          list="camera-angle-list"
                          disabled={isSceneLocked}
                          value={draft.camera_angle}
                          onChange={(e) => {
                            setDraft({ ...draft, camera_angle: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                        <datalist id="camera-angle-list">
                          {CAMERA_ANGLE_SUGGESTIONS.map((item) => (
                            <option key={item} value={item} />
                          ))}
                        </datalist>
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Chuyển động máy
                        </label>
                        <input
                          list="camera-move-list"
                          disabled={isSceneLocked}
                          value={draft.camera_movement}
                          onChange={(e) => {
                            setDraft({ ...draft, camera_movement: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                        <datalist id="camera-move-list">
                          {CAMERA_MOVEMENT_SUGGESTIONS.map((item) => (
                            <option key={item} value={item} />
                          ))}
                        </datalist>
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Ánh sáng
                        </label>
                        <input
                          type="text"
                          disabled={isSceneLocked}
                          value={draft.lighting}
                          onChange={(e) => {
                            setDraft({ ...draft, lighting: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Bố cục
                        </label>
                        <input
                          type="text"
                          disabled={isSceneLocked}
                          value={draft.composition}
                          onChange={(e) => {
                            setDraft({ ...draft, composition: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className="font-label text-label-sm text-on-surface-muted">
                          Tâm trạng (Mood)
                        </label>
                        <input
                          type="text"
                          disabled={isSceneLocked}
                          value={draft.mood}
                          onChange={(e) => {
                            setDraft({ ...draft, mood: e.target.value });
                            setIsDirty(true);
                          }}
                          className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                        />
                      </div>
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="font-label text-label-sm text-on-surface-muted">
                        Chuyển động chủ thể
                      </label>
                      <input
                        type="text"
                        disabled={isSceneLocked}
                        value={draft.subject_movement}
                        onChange={(e) => {
                          setDraft({ ...draft, subject_movement: e.target.value });
                          setIsDirty(true);
                        }}
                        className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm disabled:opacity-60"
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="font-label text-label-sm text-secondary">
                        Prompt tạo ảnh (Image Prompt)
                      </label>
                      <textarea
                        rows={3}
                        disabled={isSceneLocked}
                        value={draft.image_prompt}
                        onChange={(e) => {
                          setDraft({ ...draft, image_prompt: e.target.value });
                          setIsDirty(true);
                        }}
                        placeholder="Prompt tiếng Anh chi tiết cho khung hình chủ đạo..."
                        className="p-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs resize-y disabled:opacity-60"
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="font-label text-label-sm text-on-surface-muted">
                        Prompt chuyển động video (dùng cho M6)
                      </label>
                      <textarea
                        rows={2}
                        disabled={isSceneLocked}
                        value={draft.video_prompt}
                        onChange={(e) => {
                          setDraft({ ...draft, video_prompt: e.target.value });
                          setIsDirty(true);
                        }}
                        placeholder="Gợi ý chuyển động camera & chủ thể cho bước tạo video..."
                        className="p-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs resize-y disabled:opacity-60"
                      />
                    </div>
                  </div>

                  {/* Inspector Footer Actions */}
                  <div className="flex flex-col gap-2 pt-2 border-t border-border">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={handleSaveScene}
                        disabled={isSceneLocked || !isDirty || busyAction !== null}
                        className="flex-1 h-9 inline-flex items-center justify-center gap-1.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
                      >
                        <Icon name="save" className="text-[17px]" />
                        <span>{busyAction === 'save_scene' ? 'Đang lưu...' : 'Lưu thay đổi'}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/visual-studio?projectId=${storyboard.project_id}&sceneId=${selectedScene.id}`,
                          )
                        }
                        className="h-9 px-3 inline-flex items-center justify-center gap-1.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90"
                      >
                        <Icon name="auto_awesome" className="text-[16px]" />
                        <span>Studio ảnh</span>
                      </button>
                    </div>

                    {!isSceneLocked && (
                      <div className="flex items-center justify-between gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => handleSplitScene(selectedScene)}
                          disabled={busyAction !== null}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                        >
                          <Icon name="call_split" className="text-[15px]" />
                          <span>Tách đôi cảnh</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteScene(selectedScene)}
                          disabled={busyAction !== null}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-[#3A1412] border border-error/40 text-[#FF9B95] hover:opacity-90 font-label text-label-sm"
                        >
                          <Icon name="delete" className="text-[15px]" />
                          <span>Xóa cảnh</span>
                        </button>
                      </div>
                    )}
                  </div>
                </>
              )}
            </Panel>
          </aside>
        </div>
      )}
    </div>
  );
}
