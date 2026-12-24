import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import { MusicLyricsStudioPanel } from '../components/audio/MusicLyricsStudioPanel';
import { VietnameseVoiceStudioPanel } from '../components/audio/VietnameseVoiceStudioPanel';
import { FreeCreativeAssetStudioPanel } from '../components/creative_assets/FreeCreativeAssetStudioPanel';
import { Explainer2DStudioPanel } from '../components/explainer_2d/Explainer2DStudioPanel';
import { FilmmakingPipelinePanel } from '../components/filmmaking/FilmmakingPipelinePanel';
import { FlatVectorMusicVideoPanel } from '../components/flat_vector/FlatVectorMusicVideoPanel';
import { GoogleFlowBridgePanel } from '../components/flow/GoogleFlowBridgePanel';
import { RemotionStudioPanel } from '../components/remotion/RemotionStudioPanel';
import { VisualDiversityStudioPanel } from '../components/visual_diversity/VisualDiversityStudioPanel';
import type {
  AudioRenderWorkspaceData,
  FlowBridgeWorkspaceData,
  FlowHandoffExportData,
  GenerationJob,
  HealthResponse,
  MusicStudioWorkspaceData,
  ProjectListItem,
  RemotionWorkspaceData,
  RenderEstimateData,
  VideoTakeItem,
  VideoWorkspaceData,
} from '../types/api';
import { formatDateTimeVN, JOB_STATUS_LABELS } from '../utils/format';
import {
  Badge,
  EmptyState,
  ErrorBanner,
  Icon,
  LoadingCard,
  Panel,
} from '../components/ui/Primitives';

type CenterTab =
  | 'creative_assets_free'
  | 'voice_studio_local'
  | 'explainer_2d'
  | 'visual_diversity'
  | 'flat_vector_mv'
  | 'remotion_studio'
  | 'filmmaking_3d'
  | 'music_studio'
  | 'flow_bridge'
  | 'video_takes'
  | 'audio_render'
  | 'jobs';

function formatMs(ms: number | null): string {
  if (!ms || ms <= 0) return '00:00';
  const sec = Math.floor(ms / 1000);
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
}

export function GenerationCenterPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = (searchParams.get('tab') as CenterTab | null) ?? 'flow_bridge';
  const [activeTab, setActiveTab] = useState<CenterTab>(
    ['creative_assets_free', 'voice_studio_local', 'explainer_2d', 'visual_diversity', 'flat_vector_mv', 'remotion_studio', 'filmmaking_3d', 'music_studio', 'flow_bridge', 'video_takes', 'audio_render', 'jobs'].includes(initialTab)
      ? initialTab
      : 'flow_bridge',
  );

  // Shared projects list
  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Google Flow Bridge (Primary Google AI Pro Workflow)
  const [flowWs, setFlowWs] = useState<FlowBridgeWorkspaceData | null>(null);

  // M10 Remotion Motion Studio & Music Studio
  const [remotionWs, setRemotionWs] = useState<RemotionWorkspaceData | null>(null);
  const [musicWs, setMusicWs] = useState<MusicStudioWorkspaceData | null>(null);

  // M6 Video Takes state
  const [videoWs, setVideoWs] = useState<VideoWorkspaceData | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string>('');
  const [videoPrompt, setVideoPrompt] = useState('');
  const [videoAspect, setVideoAspect] = useState('16:9');
  const [videoDuration, setVideoDuration] = useState(6);
  const [videoRes, setVideoRes] = useState('720p');
  const [numTakes, setNumTakes] = useState(1);
  const [useSceneImage, setUseSceneImage] = useState(true);
  const [confirmVideoCost, setConfirmVideoCost] = useState(false);
  const [handoffResult, setHandoffResult] = useState<FlowHandoffExportData | null>(null);
  const flowImportInputRef = useRef<HTMLInputElement | null>(null);

  // M7 Audio, Subtitles & FFmpeg Render state
  const [audioWs, setAudioWs] = useState<AudioRenderWorkspaceData | null>(null);
  const [ttsTitle, setTtsTitle] = useState('Giọng đọc chính');
  const [ttsText, setTtsText] = useState('');
  const [ttsVoice, setTtsVoice] = useState('Kore');
  const [ttsStyle, setTtsStyle] = useState('Rõ ràng, truyền cảm hứng');
  const [confirmTtsCost, setConfirmTtsCost] = useState(false);
  const [audioUploadType, setAudioUploadType] = useState('MUSIC');
  const [audioUploadTitle, setAudioUploadTitle] = useState('');
  const [audioUploadRights, setAudioUploadRights] = useState('Nhạc nền bản quyền tự do / Tự sở hữu');
  const audioFileInputRef = useRef<HTMLInputElement | null>(null);

  const [subText, setSubText] = useState('');
  const [subBurnIn, setSubBurnIn] = useState(false);

  const [renderPreset, setRenderPreset] = useState('16:9_1080P');
  const [renderTitle, setRenderTitle] = useState('');
  const [renderTransition, setRenderTransition] = useState<'CUT' | 'FADE'>('FADE');
  const [renderDucking, setRenderDucking] = useState(true);
  const [renderEstimate, setRenderEstimate] = useState<RenderEstimateData | null>(null);

  // Job queue state
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);

  const loadJobsAndHealth = async () => {
    const [j, h] = await Promise.all([
      api.listJobs(statusFilter === 'ALL' ? undefined : statusFilter),
      api.getHealth(),
    ]);
    setJobs(j);
    setHealth(h);
  };

  const loadProjectProductionData = async (pid: string) => {
    if (!pid) return;
    const [fws, vws, aws, rws, mws] = await Promise.all([
      api.getFlowBridgeWorkspace(pid),
      api.getVideoWorkspace(pid),
      api.getAudioRenderWorkspace(pid),
      api.getRemotionWorkspace(pid),
      api.getMusicStudioWorkspace(pid),
    ]);
    setFlowWs(fws);
    setVideoWs(vws);
    setAudioWs(aws);
    setRemotionWs(rws);
    setMusicWs(mws);
    const firstScene = vws.scenes[0] ?? null;
    setSelectedSceneId((prev) =>
      prev && vws.scenes.some((s) => s.id === prev) ? prev : firstScene?.id ?? '',
    );
    if (firstScene) {
      setVideoPrompt(firstScene.video_prompt || firstScene.image_prompt || firstScene.title);
    }
    setSubText(aws.subtitle?.content_text ?? '');
    setSubBurnIn(aws.subtitle?.burn_in ?? false);
    const defaultPreset = vws.project_aspect_ratio === '9:16' ? '9:16_1080P' : '16:9_1080P';
    setRenderPreset(defaultPreset);
    const est = await api.estimateRender(pid, defaultPreset);
    setRenderEstimate(est);
  };

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [projList] = await Promise.all([api.listProjects(), loadJobsAndHealth()]);
      setProjects(projList);
      const paramPid = searchParams.get('projectId');
      const pid = (paramPid && projList.some((p) => p.id === paramPid) ? paramPid : projList[0]?.id) ?? '';
      setSelectedProjectId(pid);
      if (pid) {
        await loadProjectProductionData(pid);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải dữ liệu Trung tâm tạo nội dung.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!loading) {
      void loadJobsAndHealth();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const handleProjectChange = async (pid: string) => {
    setSelectedProjectId(pid);
    setHandoffResult(null);
    setSuccessMsg(null);
    setError(null);
    setSearchParams({ tab: activeTab, ...(pid ? { projectId: pid } : {}) });
    if (pid) {
      setBusy('switch');
      try {
        await loadProjectProductionData(pid);
      } catch (err) {
        setError(err instanceof ApiClientError ? err.message : 'Không thể tải dữ liệu dự án.');
      } finally {
        setBusy(null);
      }
    }
  };

  const handlePresetChange = async (presetKey: string) => {
    setRenderPreset(presetKey);
    if (!selectedProjectId) return;
    try {
      const est = await api.estimateRender(selectedProjectId, presetKey);
      setRenderEstimate(est);
    } catch {
      // ignore
    }
  };

  // --- M6 Handlers ---
  const veoCapability = useMemo(
    () => videoWs?.capabilities.find((c) => c.provider_key === 'google_veo') ?? null,
    [videoWs],
  );

  const sceneTakes: VideoTakeItem[] = useMemo(() => {
    if (!videoWs) return [];
    if (!selectedSceneId) return videoWs.takes;
    return videoWs.takes.filter((t) => t.scene_id === selectedSceneId);
  }, [videoWs, selectedSceneId]);

  const handleGenerateVideoTakes = async () => {
    if (!selectedProjectId || !selectedSceneId || !confirmVideoCost) return;
    setBusy('gen_video');
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await api.generateVideoTakes(selectedProjectId, {
        scene_id: selectedSceneId,
        prompt: videoPrompt.trim(),
        aspect_ratio: videoAspect,
        duration_seconds: videoDuration,
        resolution: videoRes,
        num_takes: numTakes,
        use_scene_image: useSceneImage,
        confirm_cost: true,
      });
      setConfirmVideoCost(false);
      await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
      setSuccessMsg(`Đã tạo xong ${created.length} bản quay (take) video cho phân cảnh.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo video từ Veo API.');
    } finally {
      setBusy(null);
    }
  };

  const handleExportFlow = async () => {
    if (!selectedProjectId || !selectedSceneId) return;
    setBusy('flow_export');
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await api.exportFlowHandoff(selectedProjectId, selectedSceneId);
      setHandoffResult(res);
      setSuccessMsg(`Đã đóng gói gói Google Flow Handoff (${res.filename}).`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể xuất gói Google Flow Handoff.');
    } finally {
      setBusy(null);
    }
  };

  const handleImportFlowFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !selectedProjectId || !selectedSceneId) return;
    setBusy('flow_import');
    setError(null);
    setSuccessMsg(null);
    try {
      await api.importFlowTake(selectedProjectId, selectedSceneId, file, {
        prompt_used: videoPrompt,
        notes: 'Nhập thủ công từ Google Flow',
      });
      await loadProjectProductionData(selectedProjectId);
      setSuccessMsg('Đã nhập clip MP4 từ Google Flow và gắn vào phân cảnh.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể nhập tệp video từ Flow.');
    } finally {
      setBusy(null);
    }
  };

  const handleUpdateTake = async (
    takeId: string,
    patch: { status?: 'READY' | 'SELECTED' | 'REJECTED'; is_favorite?: boolean },
  ) => {
    if (!selectedProjectId) return;
    setBusy(`take_${takeId}`);
    setError(null);
    try {
      await api.updateVideoTake(selectedProjectId, takeId, patch);
      await loadProjectProductionData(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật trạng thái take.');
    } finally {
      setBusy(null);
    }
  };

  // --- M7 Handlers ---
  const handleGenerateTTS = async () => {
    if (!selectedProjectId || !ttsText.trim() || !confirmTtsCost) return;
    setBusy('tts');
    setError(null);
    setSuccessMsg(null);
    try {
      await api.generateTTS(selectedProjectId, {
        title: ttsTitle.trim() || 'Giọng đọc AI',
        text: ttsText.trim(),
        voice_id: ttsVoice,
        style_instruction: ttsStyle.trim() || null,
        confirm_cost: true,
      });
      setConfirmTtsCost(false);
      await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
      setSuccessMsg('Đã tổng hợp giọng đọc tiếng Việt thành công.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tổng hợp giọng đọc TTS.');
    } finally {
      setBusy(null);
    }
  };

  const handleUploadAudioFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !selectedProjectId) return;
    setBusy('audio_upload');
    setError(null);
    try {
      await api.uploadAudioTrack(selectedProjectId, file, {
        track_type: audioUploadType,
        title: audioUploadTitle.trim() || undefined,
        volume_db: audioUploadType === 'VOICEOVER' ? 0 : -12,
        rights_note: audioUploadRights,
      });
      setAudioUploadTitle('');
      await loadProjectProductionData(selectedProjectId);
      setSuccessMsg('Đã tải lên track âm thanh cục bộ.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải tệp âm thanh.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveSubtitles = async (autoFromScenes: boolean) => {
    if (!selectedProjectId) return;
    setBusy('subtitles');
    setError(null);
    try {
      const sub = await api.upsertSubtitles(selectedProjectId, {
        language: 'vi',
        format: 'SRT',
        content_text: autoFromScenes ? undefined : subText,
        auto_generate_from_scenes: autoFromScenes,
        burn_in: subBurnIn,
      });
      setSubText(sub.content_text);
      await loadProjectProductionData(selectedProjectId);
      setSuccessMsg(autoFromScenes ? 'Đã tự động sinh phụ đề SRT từ lời thoại các phân cảnh.' : 'Đã lưu phụ đề SRT.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu phụ đề.');
    } finally {
      setBusy(null);
    }
  };

  const handleExecuteRender = async () => {
    if (!selectedProjectId) return;
    setBusy('render');
    setError(null);
    setSuccessMsg(null);
    try {
      const out = await api.executeRender(selectedProjectId, {
        title: renderTitle.trim() || undefined,
        preset: renderPreset,
        burn_subtitles: subBurnIn,
        audio_ducking: renderDucking,
        transition_type: renderTransition,
      });
      await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
      setSuccessMsg(
        `Render MP4 thành công (${out.target_width}×${out.target_height}, ${formatMs(out.duration_ms)}). Đã lưu vào Thư viện video!`,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'FFmpeg render gặp lỗi.');
    } finally {
      setBusy(null);
    }
  };

  const handleCancelJob = async (jobId: string) => {
    await api.cancelJob(jobId);
    await loadJobsAndHealth();
  };

  const handleRetryJob = async (jobId: string) => {
    setError(null);
    try {
      await api.retryJob(jobId);
      await loadJobsAndHealth();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể thử lại tác vụ.');
    }
  };

  const succeededCount = jobs.filter((j) => j.status === 'SUCCEEDED').length;
  const failedCount = jobs.filter((j) => j.status === 'FAILED').length;

  return (
    <div className="flex flex-col gap-gutter-xl">
      <input
        ref={flowImportInputRef}
        type="file"
        accept="video/mp4,video/quicktime,video/webm,.mkv"
        className="hidden"
        onChange={handleImportFlowFile}
      />
      <input
        ref={audioFileInputRef}
        type="file"
        accept="audio/*,.wav,.mp3,.m4a,.ogg,.flac"
        className="hidden"
        onChange={handleUploadAudioFile}
      />

      {/* Top Header + Tabs */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="font-headline text-headline-lg text-on-surface">
            Trung tâm tạo nội dung &amp; Hậu kỳ
          </h1>
          <p className="font-body text-body-md text-on-surface-muted">
            Quản lý tạo video nhiều take / Google Flow Handoff (M6), giọng đọc tiếng Việt / phụ đề / render FFmpeg (M7) và hàng đợi tác vụ SQLite.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Chọn dự án sản xuất"
            value={selectedProjectId}
            onChange={(e) => handleProjectChange(e.target.value)}
            className="h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-md min-w-[220px]"
          >
            {projects.length === 0 && <option value="">Chưa có dự án nào</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.aspect_ratio})
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
          >
            <Icon name="refresh" className="text-[17px]" />
            <span>Làm mới</span>
          </button>
        </div>
      </section>

      {/* Main Mode Tabs */}
      <Panel className="p-2 flex flex-wrap items-center gap-2">
        {(
          [
            ['creative_assets_free', 'Kho Tài Nguyên Miễn Phí (Ảnh/SVG)', 'image'],
            ['voice_studio_local', 'Giọng Đọc Việt Cục Bộ (Local CPU)', 'record_voice_over'],
            ['explainer_2d', 'Giải Thích 2D (M11.1)', 'layers'],
            ['visual_diversity', 'Chất Lượng & Đa Dạng Thị Giác (M10.4)', 'auto_awesome'],
            ['flat_vector_mv', 'Studio MV Hoạt Hình (M10.3)', 'palette'],
            ['remotion_studio', 'Remotion Studio (M10)', 'animation'],
            ['filmmaking_3d', 'Phim 3D & Phụ đề (Three.js)', 'deployed_code'],
            ['music_studio', 'Âm nhạc & Lời bài hát', 'music_note'],
            ['flow_bridge', 'Google Flow Bridge (Google AI Pro)', 'move_up'],
            ['video_takes', 'Video API trả phí (Veo / Kling)', 'videocam'],
            ['audio_render', 'Âm thanh, Phụ đề & Render FFmpeg (M7)', 'graphic_eq'],
            ['jobs', `Hàng đợi tác vụ (${jobs.length})`, 'bolt'],
          ] as const
        ).map(([id, label, icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              setActiveTab(id);
              setSearchParams({ tab: id, ...(selectedProjectId ? { projectId: selectedProjectId } : {}) });
            }}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded font-label text-label-md transition-colors ${
              activeTab === id
                ? 'bg-primary text-on-primary'
                : 'text-on-surface-muted hover:text-on-surface hover:bg-elevated'
            }`}
          >
            <Icon name={icon} className="text-[18px]" />
            <span>{label}</span>
          </button>
        ))}
      </Panel>

      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}
      {successMsg && (
        <div className="p-3 rounded-md bg-success-container border border-success/40 text-on-success-container font-body text-body-md flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon name="check_circle" className="text-success text-[18px]" />
            <span>{successMsg}</span>
          </div>
          <Link to="/video-library" className="font-label text-label-md text-success hover:underline">
            Mở Thư viện video →
          </Link>
        </div>
      )}

      {loading ? (
        <LoadingCard label="Đang tải Trung tâm tạo nội dung..." />
      ) : activeTab === 'creative_assets_free' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="image"
            title="Chưa chọn dự án cho Kho Tài Nguyên Miễn Phí"
            description="Hãy chọn hoặc tạo một dự án để tạo prompt ảnh miễn phí, nhập ảnh/SVG Inkscape/Krita và quản lý Character & Environment Studio."
          />
        ) : (
          <FreeCreativeAssetStudioPanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'voice_studio_local' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="record_voice_over"
            title="Chưa chọn dự án cho Studio Giọng Đọc Việt Cục Bộ"
            description="Hãy chọn hoặc tạo một dự án để tạo giọng thuyết minh tiếng Việt hoàn toàn cục bộ trên CPU bằng KorvaTTS / ZeroTTS."
          />
        ) : (
          <VietnameseVoiceStudioPanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'explainer_2d' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="layers"
            title="Chưa chọn dự án cho Studio Giải Thích 2D (M11.1)"
            description="Hãy chọn hoặc tạo một dự án để dựng video giải thích quy trình 2D có mặt cắt cutaway và phụ đề highlight từng từ."
          />
        ) : (
          <Explainer2DStudioPanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            remotionWs={remotionWs}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'visual_diversity' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="auto_awesome"
            title="Chưa chọn dự án cho Studio Chất Lượng & Đa Dạng Thị Giác (M10.4)"
            description="Hãy chọn hoặc tạo một dự án để trải nghiệm 8 phong cách thị giác, Creative Director Brief, Cổng duyệt 3 ứng viên Keyframe và Visual QA."
          />
        ) : (
          <VisualDiversityStudioPanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            remotionWs={remotionWs}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'flat_vector_mv' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="palette"
            title="Chưa chọn dự án cho Studio MV Hoạt Hình Phẳng"
            description="Hãy chọn hoặc tạo một dự án để thiết kế MV hoạt hình phẳng 2D với chữ động tiếng Việt (1920×1080 & 1080×1920)."
          />
        ) : (
          <FlatVectorMusicVideoPanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            remotionWs={remotionWs}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'remotion_studio' ? (
        !remotionWs ? (
          <EmptyState
            icon="animation"
            title="Chưa có dự án nào cho Remotion Motion Studio"
            description="Hãy tạo dự án và phân cảnh trong Studio kiến thức hoặc Studio phân cảnh để dựng video bằng Remotion."
            action={
              <Link
                to="/storyboard-studio"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="view_carousel" className="text-[18px]" />
                <span>Mở Studio phân cảnh</span>
              </Link>
            }
          />
        ) : (
          <RemotionStudioPanel
            workspace={remotionWs}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'filmmaking_3d' ? (
        !selectedProjectId ? (
          <EmptyState
            icon="deployed_code"
            title="Chưa chọn dự án cho Filmmaking 3D & Caption Engine"
            description="Hãy chọn hoặc tạo một dự án để dùng Style Blueprint, Caption Engine (words.json / captions.ass) và Render 2 bản Three.js + Remotion."
          />
        ) : (
          <FilmmakingPipelinePanel
            projectId={selectedProjectId}
            projectTitle={projects.find((p) => p.id === selectedProjectId)?.title ?? 'Dự án'}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'music_studio' ? (
        !musicWs ? (
          <EmptyState
            icon="music_note"
            title="Chưa có dự án nào cho Studio Âm nhạc & Lời bài hát"
            description="Hãy tạo dự án mới với chế độ Video ca nhạc, Video thuyết minh hoặc Video kết hợp."
            action={
              <Link
                to="/knowledge-studio?new=1"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="add" className="text-[18px]" />
                <span>Tạo dự án mới</span>
              </Link>
            }
          />
        ) : (
          <MusicLyricsStudioPanel
            workspace={musicWs}
            onRefresh={async () => {
              await Promise.all([loadProjectProductionData(selectedProjectId), loadJobsAndHealth()]);
            }}
            onSuccess={(msg) => setSuccessMsg(msg)}
            onGoToRemotion={() => {
              setActiveTab('remotion_studio');
              setSearchParams({
                tab: 'remotion_studio',
                ...(selectedProjectId ? { projectId: selectedProjectId } : {}),
              });
            }}
            onGoToNarration={() => {
              setActiveTab('audio_render');
              setSearchParams({
                tab: 'audio_render',
                ...(selectedProjectId ? { projectId: selectedProjectId } : {}),
              });
            }}
          />
        )
      ) : activeTab === 'flow_bridge' ? (
        /* ==================== PRIMARY TAB: GOOGLE FLOW BRIDGE (GOOGLE AI PRO) ==================== */
        !flowWs ? (
          <EmptyState
            icon="move_up"
            title="Chưa có dự án nào cho Google Flow Bridge"
            description="Hãy tạo dự án và phân cảnh trong Studio phân cảnh để bắt đầu xuất gói tài nguyên cho Google Flow."
            action={
              <Link
                to="/storyboard-studio"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="view_carousel" className="text-[18px]" />
                <span>Mở Studio phân cảnh</span>
              </Link>
            }
          />
        ) : (
          <GoogleFlowBridgePanel
            workspace={flowWs}
            onRefresh={async () => {
              if (selectedProjectId) {
                await Promise.all([
                  loadProjectProductionData(selectedProjectId),
                  loadJobsAndHealth(),
                ]);
              }
            }}
            onSwitchToRender={() => {
              setActiveTab('audio_render');
              setSearchParams({
                tab: 'audio_render',
                ...(selectedProjectId ? { projectId: selectedProjectId } : {}),
              });
            }}
            onError={(msg) => setError(msg)}
            onSuccess={(msg) => setSuccessMsg(msg)}
          />
        )
      ) : activeTab === 'video_takes' ? (
        /* ==================== M6 TAB: VIDEO TAKES & FLOW HANDOFF ==================== */
        !videoWs || videoWs.scenes.length === 0 ? (
          <EmptyState
            icon="videocam"
            title="Dự án chưa có phân cảnh nào để tạo video"
            description="Hãy tạo phân cảnh trong Studio phân cảnh trước khi tạo video takes bằng Google Veo hoặc xuất gói Google Flow Manual Handoff."
            action={
              <Link
                to={`/storyboard-studio${selectedProjectId ? `?projectId=${selectedProjectId}` : ''}`}
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="view_carousel" className="text-[18px]" />
                <span>Mở Studio phân cảnh</span>
              </Link>
            }
          />
        ) : (
          <div className="grid grid-cols-12 gap-gutter-xl items-start">
            {/* Left 8 cols: Scene Picker + Takes Grid + Flow Handoff */}
            <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-lg">
              {/* Scene Selector Strip */}
              <Panel className="p-4 flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-title-md text-on-surface">
                    Chọn phân cảnh sản xuất video ({videoWs.scenes.length} cảnh)
                  </h2>
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    {videoWs.scenes.filter((s) => s.selected_take_id).length}/{videoWs.scenes.length}{' '}
                    cảnh đã chọn take cuối
                  </span>
                </div>
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {videoWs.scenes.map((sc) => {
                    const active = sc.id === selectedSceneId;
                    return (
                      <button
                        key={sc.id}
                        type="button"
                        onClick={() => {
                          setSelectedSceneId(sc.id);
                          setVideoPrompt(sc.video_prompt || sc.image_prompt || sc.title);
                          setHandoffResult(null);
                        }}
                        className={`p-2.5 rounded border text-left min-w-[170px] shrink-0 flex flex-col gap-1 transition-colors ${
                          active
                            ? 'bg-primary-container border-primary'
                            : 'bg-elevated border-border hover:border-primary/50'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-mono-xs text-on-surface">{sc.scene_code}</span>
                          <Badge tone={sc.selected_take_id ? 'success' : 'neutral'} mono>
                            {sc.takes_count} take
                          </Badge>
                        </div>
                        <span className="font-body text-body-sm text-on-surface truncate">
                          {sc.title}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </Panel>

              {/* Google Flow Manual Handoff Panel */}
              <Panel className="p-4 border-secondary/40 flex flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <Icon name="move_up" className="text-secondary text-[19px]" />
                      <h2 className="font-headline text-title-md text-on-surface">
                        Google Flow — Quy trình Handoff &amp; Import thủ công
                      </h2>
                    </div>
                    <p className="font-body text-body-sm text-on-surface-muted">
                      Xuất gói ZIP (prompt + metadata + ảnh tham chiếu) để tạo trên Google Flow bằng trình duyệt cá nhân, sau đó nhập lại MP4 hợp lệ vào đúng phân cảnh.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={handleExportFlow}
                      className="h-9 px-3 inline-flex items-center gap-1.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md"
                    >
                      <Icon name="archive" className="text-[16px]" />
                      <span>Xuất gói Flow (ZIP)</span>
                    </button>
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={() => flowImportInputRef.current?.click()}
                      className="h-9 px-3 inline-flex items-center gap-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
                    >
                      <Icon name="upload_file" className="text-[16px]" />
                      <span>Nhập video MP4 từ Flow</span>
                    </button>
                  </div>
                </div>

                {handoffResult && (
                  <div className="p-3 rounded bg-background border border-secondary/40 flex flex-col gap-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-mono-sm text-secondary">
                        {handoffResult.filename} ({handoffResult.included_reference_images} ảnh tham chiếu)
                      </span>
                      <a
                        href={handoffResult.download_url}
                        download={handoffResult.filename}
                        className="px-3 py-1 rounded bg-secondary text-on-secondary font-label text-label-sm"
                      >
                        Tải gói ZIP
                      </a>
                    </div>
                    <ol className="list-decimal list-inside font-body text-body-sm text-on-surface-muted flex flex-col gap-1">
                      {handoffResult.instructions.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ol>
                  </div>
                )}
              </Panel>

              {/* Multiple Takes Comparison Grid */}
              <Panel className="p-4 flex flex-col gap-3">
                <h2 className="font-headline text-title-md text-on-surface">
                  Danh sách bản quay (Takes) của phân cảnh ({sceneTakes.length})
                </h2>
                {sceneTakes.length === 0 ? (
                  <p className="font-body text-body-sm text-on-surface-muted py-4 text-center">
                    Chưa có bản quay nào cho phân cảnh này. Tạo bằng Google Veo ở cột phải hoặc nhập clip từ Google Flow ở trên.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {sceneTakes.map((tk) => (
                      <div
                        key={tk.id}
                        className={`rounded-md overflow-hidden bg-background border flex flex-col ${
                          tk.status === 'SELECTED' ? 'border-success ring-1 ring-success/40' : 'border-border'
                        }`}
                      >
                        <div className="aspect-video bg-black relative">
                          {tk.video_url ? (
                            <video
                              src={tk.video_url}
                              poster={tk.thumbnail_url ?? undefined}
                              controls
                              className="w-full h-full object-contain"
                            />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center text-on-surface-muted text-body-sm">
                              Không có tệp video
                            </div>
                          )}
                        </div>
                        <div className="p-3 flex flex-col gap-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono text-mono-sm text-on-surface">
                              Take #{tk.take_no} · {tk.provider}
                            </span>
                            <Badge
                              tone={
                                tk.status === 'SELECTED'
                                  ? 'success'
                                  : tk.status === 'REJECTED'
                                    ? 'error'
                                    : 'neutral'
                              }
                            >
                              {tk.status === 'SELECTED'
                                ? 'Đã chọn'
                                : tk.status === 'REJECTED'
                                  ? 'Đã loại'
                                  : 'Sẵn sàng'}
                            </Badge>
                          </div>
                          <span className="font-mono text-mono-xs text-on-surface-muted">
                            {tk.width && tk.height ? `${tk.width}×${tk.height}` : '—'} ·{' '}
                            {formatMs(tk.duration_ms)} · {tk.model}
                          </span>
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            <button
                              type="button"
                              onClick={() => handleUpdateTake(tk.id, { status: 'SELECTED' })}
                              className="px-2.5 py-1 rounded bg-success text-on-success font-label text-label-sm"
                            >
                              Chọn take cuối
                            </button>
                            <button
                              type="button"
                              onClick={() => handleUpdateTake(tk.id, { is_favorite: !tk.is_favorite })}
                              className={`px-2 py-1 rounded border font-label text-label-sm ${
                                tk.is_favorite
                                  ? 'bg-[#36270B] text-[#F6C86E] border-warning/40'
                                  : 'bg-elevated text-on-surface-muted border-border'
                              }`}
                            >
                              ★ Yêu thích
                            </button>
                            <button
                              type="button"
                              onClick={() => handleUpdateTake(tk.id, { status: 'REJECTED' })}
                              className="px-2 py-1 rounded bg-elevated border border-border text-on-surface-muted hover:text-error font-label text-label-sm"
                            >
                              Loại
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </div>

            {/* Right 4 cols: Capability-based Veo Config + Preflight */}
            <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-lg xl:sticky xl:top-[72px]">
              <Panel className="p-gutter-xl flex flex-col gap-4">
                <div className="flex items-center justify-between gap-2 pb-3 border-b border-border">
                  <h2 className="font-headline text-title-lg text-on-panel">
                    Tạo Video API (Google Veo)
                  </h2>
                  <Badge tone={veoCapability?.configured ? 'success' : 'warning'}>
                    {veoCapability?.configured ? 'Sẵn sàng' : 'Thiếu API Key'}
                  </Badge>
                </div>

                {!flowWs?.enable_paid_video_api && (
                  <div className="p-3 rounded bg-secondary-container/40 border border-secondary/40 text-on-surface font-body text-body-sm flex flex-col gap-1.5">
                    <span>
                      <strong>Video API trả phí đang tắt theo mặc định</strong> để ưu tiên tận dụng gói <strong>Google AI Pro</strong> qua Google Flow Bridge (0 USD phí API).
                    </span>
                    <Link to="/settings" className="font-label text-label-sm text-secondary hover:underline">
                      Bật Video API trả phí trong Cài đặt →
                    </Link>
                  </div>
                )}

                {videoWs.preflight.warnings.length > 0 && (
                  <div className="p-3 rounded bg-[#241D0F] border border-warning/40 text-[#F6C86E] font-body text-body-sm flex flex-col gap-1">
                    {videoWs.preflight.warnings.map((w, i) => (
                      <span key={i}>• {w}</span>
                    ))}
                  </div>
                )}

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-secondary">Video Prompt</span>
                  <textarea
                    rows={4}
                    value={videoPrompt}
                    onChange={(e) => setVideoPrompt(e.target.value)}
                    className="p-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                  />
                </label>

                <div className="grid grid-cols-3 gap-2">
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Tỷ lệ</span>
                    <select
                      value={videoAspect}
                      onChange={(e) => setVideoAspect(e.target.value)}
                      className="h-9 px-2 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                    >
                      {(veoCapability?.supported_aspect_ratios ?? ['16:9', '9:16']).map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Thời lượng</span>
                    <select
                      value={videoDuration}
                      onChange={(e) => setVideoDuration(Number(e.target.value))}
                      className="h-9 px-2 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                    >
                      {(veoCapability?.supported_durations_sec ?? [4, 6, 8]).map((d) => (
                        <option key={d} value={d}>
                          {d}s
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Phân giải</span>
                    <select
                      value={videoRes}
                      onChange={(e) => setVideoRes(e.target.value)}
                      className="h-9 px-2 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                    >
                      {(veoCapability?.supported_resolutions ?? ['720p', '1080p']).map((res) => (
                        <option key={res} value={res}>
                          {res}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Số take mỗi lượt (tối đa {veoCapability?.max_takes_per_request ?? 2})
                  </span>
                  <div className="flex gap-1.5">
                    {[1, 2].map((n) => (
                      <button
                        key={n}
                        type="button"
                        onClick={() => setNumTakes(n)}
                        className={`px-3 py-1 rounded border font-mono text-mono-xs ${
                          numTakes === n
                            ? 'bg-primary-container text-on-primary-container border-primary'
                            : 'bg-background text-on-surface-muted border-border'
                        }`}
                      >
                        {n} take
                      </button>
                    ))}
                  </div>
                </div>

                <label className="inline-flex items-center gap-2 font-body text-body-sm text-on-surface cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useSceneImage}
                    onChange={(e) => setUseSceneImage(e.target.checked)}
                    className="accent-primary"
                  />
                  <span>Dùng ảnh chủ đạo của cảnh làm ảnh mở đầu (Image-to-Video)</span>
                </label>

                <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-2">
                  <p className="font-body text-body-sm text-on-surface-muted">
                    {videoWs.preflight.pricing_notice}
                  </p>
                  <label className="inline-flex items-start gap-2 font-label text-label-sm text-on-surface cursor-pointer">
                    <input
                      type="checkbox"
                      checked={confirmVideoCost}
                      onChange={(e) => setConfirmVideoCost(e.target.checked)}
                      className="accent-primary mt-0.5"
                    />
                    <span>Xác nhận chi phí và gửi yêu cầu tạo {numTakes} video take qua Veo API.</span>
                  </label>
                </div>

                <button
                  type="button"
                  disabled={
                    busy !== null ||
                    !videoWs.preflight.can_generate ||
                    !videoPrompt.trim() ||
                    !confirmVideoCost
                  }
                  onClick={handleGenerateVideoTakes}
                  className="w-full h-10 inline-flex items-center justify-center gap-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
                >
                  <Icon name="videocam" className="text-[19px]" />
                  <span>{busy === 'gen_video' ? 'Đang tạo video...' : `Tạo ${numTakes} Video Take`}</span>
                </button>
              </Panel>
            </aside>
          </div>
        )
      ) : activeTab === 'audio_render' ? (
        /* ==================== M7 TAB: AUDIO, SUBTITLES & FFMPEG RENDER ==================== */
        !audioWs ? (
          <EmptyState
            icon="graphic_eq"
            title="Chọn một dự án để sản xuất âm thanh và render MP4"
            description="Cần có ít nhất 1 dự án để tạo giọng đọc tiếng Việt, chỉnh phụ đề SRT và xuất video bằng FFmpeg cục bộ."
          />
        ) : (
          <div className="grid grid-cols-12 gap-gutter-xl items-start">
            {/* Left 8 cols: TTS, Audio Tracks & Subtitles */}
            <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-lg">
              {/* TTS Synthesizer */}
              <Panel className="p-gutter-xl flex flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Icon name="record_voice_over" className="text-primary text-[20px]" />
                    <h2 className="font-headline text-title-lg text-on-panel">
                      Giọng đọc AI tiếng Việt (Gemini TTS)
                    </h2>
                  </div>
                  <Badge tone={audioWs.tts_configured ? 'success' : 'warning'} mono>
                    {audioWs.tts_model}
                  </Badge>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <input
                    type="text"
                    value={ttsTitle}
                    onChange={(e) => setTtsTitle(e.target.value)}
                    placeholder="Tên track lời thoại"
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                  <select
                    value={ttsVoice}
                    onChange={(e) => setTtsVoice(e.target.value)}
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  >
                    {audioWs.voices.map((v) => (
                      <option key={v.voice_id} value={v.voice_id}>
                        {v.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    value={ttsStyle}
                    onChange={(e) => setTtsStyle(e.target.value)}
                    placeholder="Sắc thái giọng đọc..."
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                </div>

                <textarea
                  rows={3}
                  value={ttsText}
                  onChange={(e) => setTtsText(e.target.value)}
                  placeholder="Nhập hoặc dán lời thoại tiếng Việt cần đọc (bạn có thể chỉnh sửa trước khi tạo giọng)..."
                  className="p-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
                />

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label className="inline-flex items-center gap-2 font-label text-label-sm text-on-surface cursor-pointer">
                    <input
                      type="checkbox"
                      checked={confirmTtsCost}
                      onChange={(e) => setConfirmTtsCost(e.target.checked)}
                      className="accent-primary"
                    />
                    <span>Xác nhận gửi văn bản tới Gemini TTS API (Chi phí: Chưa xác định)</span>
                  </label>
                  <button
                    type="button"
                    disabled={busy !== null || !audioWs.tts_configured || !ttsText.trim() || !confirmTtsCost}
                    onClick={handleGenerateTTS}
                    className="h-9 px-4 inline-flex items-center gap-1.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
                  >
                    <Icon name="graphic_eq" className="text-[17px]" />
                    <span>{busy === 'tts' ? 'Đang tổng hợp...' : 'Tạo giọng đọc WAV'}</span>
                  </button>
                </div>
              </Panel>

              {/* Audio Tracks & Upload Music/SFX */}
              <Panel className="p-gutter-xl flex flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-headline text-title-lg text-on-panel">
                    Track âm thanh ({audioWs.tracks.length})
                  </h2>
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={audioUploadType}
                      onChange={(e) => setAudioUploadType(e.target.value)}
                      className="h-8 px-2 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                    >
                      <option value="MUSIC">Nhạc nền (Music)</option>
                      <option value="SFX">Hiệu ứng (SFX)</option>
                      <option value="AMBIENCE">Âm thanh môi trường</option>
                      <option value="VOICEOVER">Giọng thu sẵn</option>
                    </select>
                    <input
                      type="text"
                      value={audioUploadTitle}
                      onChange={(e) => setAudioUploadTitle(e.target.value)}
                      placeholder="Tên track"
                      className="h-8 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm w-32"
                    />
                    <input
                      type="text"
                      value={audioUploadRights}
                      onChange={(e) => setAudioUploadRights(e.target.value)}
                      placeholder="Ghi chú bản quyền"
                      className="h-8 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm w-44"
                    />
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={() => audioFileInputRef.current?.click()}
                      className="h-8 px-3 inline-flex items-center gap-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                    >
                      <Icon name="upload" className="text-[15px]" />
                      <span>Tải WAV/MP3</span>
                    </button>
                  </div>
                </div>

                {audioWs.tracks.length === 0 ? (
                  <p className="font-body text-body-sm text-on-surface-muted py-2">
                    Chưa có track âm thanh nào. Bạn có thể tạo giọng đọc AI ở trên hoặc tải nhạc nền/SFX hợp pháp từ máy.
                  </p>
                ) : (
                  <div className="flex flex-col gap-2">
                    {audioWs.tracks.map((tr) => (
                      <div
                        key={tr.id}
                        className="p-3 rounded bg-background border border-border flex flex-wrap items-center justify-between gap-3"
                      >
                        <div className="flex flex-col gap-0.5 min-w-0">
                          <div className="flex items-center gap-2">
                            <Badge tone={tr.track_type === 'VOICEOVER' ? 'primary' : 'secondary'}>
                              {tr.track_type}
                            </Badge>
                            <span className="font-headline text-title-md text-on-surface truncate">
                              {tr.title}
                            </span>
                            <span className="font-mono text-mono-xs text-on-surface-muted">
                              {formatMs(tr.duration_ms)} · {tr.volume_db} dB
                            </span>
                          </div>
                          {tr.rights_note && (
                            <span className="font-body text-body-sm text-on-surface-muted">
                              {tr.rights_note}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          {tr.audio_url && <audio src={tr.audio_url} controls className="h-8" />}
                          <button
                            type="button"
                            onClick={async () => {
                              await api.deleteAudioTrack(selectedProjectId, tr.id);
                              await loadProjectProductionData(selectedProjectId);
                            }}
                            className="p-1.5 rounded hover:bg-elevated text-on-surface-muted hover:text-error"
                          >
                            <Icon name="delete" className="text-[16px]" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>

              {/* Subtitles SRT Editor */}
              <Panel className="p-gutter-xl flex flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-headline text-title-lg text-on-panel">Phụ đề tiếng Việt (SRT)</h2>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={() => handleSaveSubtitles(true)}
                      className="h-8 px-3 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-sm"
                    >
                      Tự sinh SRT từ phân cảnh
                    </button>
                    <button
                      type="button"
                      disabled={busy !== null || !subText.trim()}
                      onClick={() => handleSaveSubtitles(false)}
                      className="h-8 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
                    >
                      Lưu phụ đề
                    </button>
                  </div>
                </div>
                <textarea
                  rows={5}
                  value={subText}
                  onChange={(e) => setSubText(e.target.value)}
                  placeholder={"1\n00:00:00,000 --> 00:00:05,000\nLời phụ đề tiếng Việt..."}
                  className="p-3 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                />
                <label className="inline-flex items-center gap-2 font-body text-body-sm text-on-surface cursor-pointer">
                  <input
                    type="checkbox"
                    checked={subBurnIn}
                    onChange={(e) => setSubBurnIn(e.target.checked)}
                    className="accent-primary"
                  />
                  <span>Gắn cứng phụ đề lên khung hình (Burn-in) khi xuất MP4 (tắt = gắn track phụ đề mềm)</span>
                </label>
              </Panel>
            </div>

            {/* Right 4 cols: FFmpeg Render Preset, Estimate & Execute */}
            <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-lg xl:sticky xl:top-[72px]">
              <Panel className="p-gutter-xl flex flex-col gap-4">
                <div className="flex items-center justify-between pb-3 border-b border-border">
                  <h2 className="font-headline text-title-lg text-on-panel">Xuất video FFmpeg</h2>
                  <Badge tone={audioWs.ffmpeg_available ? 'success' : 'error'}>
                    {audioWs.ffmpeg_available ? 'FFmpeg sẵn sàng' : 'Thiếu FFmpeg'}
                  </Badge>
                </div>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-on-surface-muted">Tên bản xuất MP4</span>
                  <input
                    type="text"
                    value={renderTitle}
                    onChange={(e) => setRenderTitle(e.target.value)}
                    placeholder={`${audioWs.project_title} (Final)`}
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-on-surface-muted">Preset đầu ra</span>
                  <select
                    value={renderPreset}
                    onChange={(e) => handlePresetChange(e.target.value)}
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  >
                    {audioWs.presets.map((p) => (
                      <option key={p.preset_key} value={p.preset_key}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm text-on-surface-muted">Chuyển cảnh</span>
                  <div className="flex gap-1.5">
                    {(['CUT', 'FADE'] as const).map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setRenderTransition(t)}
                        className={`px-3 py-1 rounded border font-mono text-mono-xs ${
                          renderTransition === t
                            ? 'bg-primary-container text-on-primary-container border-primary'
                            : 'bg-background text-on-surface-muted border-border'
                        }`}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </div>

                <label className="inline-flex items-center gap-2 font-body text-body-sm text-on-surface cursor-pointer">
                  <input
                    type="checkbox"
                    checked={renderDucking}
                    onChange={(e) => setRenderDucking(e.target.checked)}
                    className="accent-primary"
                  />
                  <span>Tự động giảm âm lượng nhạc nền khi có giọng đọc (Audio Ducking)</span>
                </label>

                {renderEstimate && (
                  <div className="p-3 rounded bg-background border border-border flex flex-col gap-1.5 font-body text-body-sm">
                    <div className="flex justify-between">
                      <span className="text-on-surface-muted">Số cảnh / Thời lượng dự kiến:</span>
                      <span className="font-mono text-on-surface">
                        {renderEstimate.scenes_count} cảnh · {renderEstimate.estimated_duration_sec}s
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-on-surface-muted">Nguồn gốc lớn nhất:</span>
                      <span className="font-mono text-on-surface">
                        {renderEstimate.source_max_resolution}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-on-surface-muted">Dung lượng ước tính:</span>
                      <span className="font-mono text-secondary">
                        ~{renderEstimate.estimated_size_mb} MB
                      </span>
                    </div>
                    {renderEstimate.upscale_warning && (
                      <div className="mt-1 p-2 rounded bg-[#36270B] border border-warning/40 text-[#F6C86E] text-[12px]">
                        {renderEstimate.upscale_warning}
                      </div>
                    )}
                  </div>
                )}

                <button
                  type="button"
                  disabled={
                    busy !== null ||
                    !audioWs.ffmpeg_available ||
                    (renderEstimate?.scenes_count ?? 0) === 0
                  }
                  onClick={handleExecuteRender}
                  className="w-full h-10 inline-flex items-center justify-center gap-2 rounded bg-success text-on-success font-label text-label-lg hover:opacity-90 disabled:opacity-40"
                >
                  <Icon name="movie_creation" className="text-[19px]" />
                  <span>{busy === 'render' ? 'Đang render MP4...' : 'Render MP4 bằng FFmpeg'}</span>
                </button>
              </Panel>
            </aside>
          </div>
        )
      ) : (
        /* ==================== TAB 3: PERSISTENT JOB QUEUE ==================== */
        <div className="grid grid-cols-12 gap-gutter-xl items-start">
          <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-lg">
            <Panel className="p-3 flex flex-wrap items-center gap-2">
              {[
                { id: 'ALL', label: `Tất cả (${jobs.length})` },
                { id: 'RUNNING', label: 'Đang chạy' },
                { id: 'QUEUED', label: 'Đang chờ' },
                { id: 'SUCCEEDED', label: 'Hoàn thành' },
                { id: 'FAILED', label: 'Thất bại' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setStatusFilter(tab.id)}
                  className={`px-3 py-1.5 rounded-full font-label text-label-md border transition-colors ${
                    statusFilter === tab.id
                      ? 'bg-elevated text-on-surface border-primary'
                      : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </Panel>

            {jobs.length === 0 ? (
              <EmptyState
                icon="bolt"
                title="Chưa có tác vụ AI nào"
                description="Mọi tác vụ tạo kịch bản, phân tích video, tạo ảnh, tạo video take, TTS và render FFmpeg sẽ được lưu vết bền vững tại đây."
              />
            ) : (
              <div className="flex flex-col gap-3">
                {jobs.map((job) => {
                  const st = JOB_STATUS_LABELS[job.status] ?? {
                    label: job.status,
                    tone: 'neutral' as const,
                  };
                  return (
                    <Panel key={job.id} className="p-5 flex flex-col gap-3">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="flex flex-col gap-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-headline text-title-lg text-on-surface">
                              {job.job_type}
                            </span>
                            <Badge tone={st.tone}>{st.label}</Badge>
                          </div>
                          <span className="font-mono text-mono-xs text-on-surface-muted">
                            Provider: {job.provider} · Model: {job.model ?? '—'} · Tạo lúc{' '}
                            {formatDateTimeVN(job.created_at)}
                          </span>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {['QUEUED', 'RUNNING', 'PENDING'].includes(job.status) && (
                            <button
                              type="button"
                              onClick={() => handleCancelJob(job.id)}
                              className="px-3 py-1 rounded bg-elevated border border-border hover:border-error font-label text-label-md text-on-surface"
                            >
                              Hủy
                            </button>
                          )}
                          {['FAILED', 'CANCELLED'].includes(job.status) && (
                            <button
                              type="button"
                              onClick={() => handleRetryJob(job.id)}
                              className="px-3 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
                            >
                              Thử lại
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="w-full h-1.5 rounded-full bg-background overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            job.status === 'FAILED'
                              ? 'bg-error'
                              : job.status === 'SUCCEEDED'
                                ? 'bg-success'
                                : 'bg-primary'
                          }`}
                          style={{ width: `${job.progress}%` }}
                        />
                      </div>

                      {job.error_message && (
                        <p className="font-body text-body-sm text-[#FF9B95]">
                          Lỗi ({job.error_code ?? 'ERROR'}): {job.error_message}
                        </p>
                      )}

                      {job.events.length > 0 && (
                        <div className="pt-2 border-t border-border flex flex-col gap-1">
                          {job.events.slice(-3).map((ev) => (
                            <div
                              key={ev.id}
                              className="font-mono text-[11px] text-on-surface-muted flex gap-2"
                            >
                              <span className="text-secondary shrink-0">
                                {formatDateTimeVN(ev.created_at)}
                              </span>
                              <span>{ev.message}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </Panel>
                  );
                })}
              </div>
            )}
          </div>

          <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
            <Panel className="p-gutter-xl flex flex-col gap-3">
              <header className="flex items-center justify-between">
                <h2 className="font-headline text-title-lg text-on-panel">Trạng thái Worker cục bộ</h2>
                <Badge tone={health?.worker.online ? 'success' : 'neutral'}>
                  {health?.worker.online ? 'Đang chạy' : 'Chưa bật worker'}
                </Badge>
              </header>
              <p className="font-body text-body-sm text-on-surface-muted">
                Tiến trình worker nền xử lý các tác vụ hàng đợi SQLite độc lập với API server.
              </p>
              {health?.worker.last_seen_utc && (
                <span className="font-mono text-mono-xs text-on-surface-muted">
                  Heartbeat gần nhất: {formatDateTimeVN(health.worker.last_seen_utc)}
                </span>
              )}
            </Panel>

            <Panel className="p-gutter-xl flex flex-col gap-3">
              <h2 className="font-headline text-title-lg text-on-panel">Tổng hợp tác vụ</h2>
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded bg-elevated border border-border">
                  <span className="font-body text-body-sm text-on-surface-muted block">Hoàn thành</span>
                  <span className="font-mono text-[22px] font-semibold text-success tabular-nums">
                    {succeededCount}
                  </span>
                </div>
                <div className="p-3 rounded bg-elevated border border-border">
                  <span className="font-body text-body-sm text-on-surface-muted block">Thất bại</span>
                  <span className="font-mono text-[22px] font-semibold text-error tabular-nums">
                    {failedCount}
                  </span>
                </div>
              </div>
            </Panel>
          </aside>
        </div>
      )}
    </div>
  );
}
