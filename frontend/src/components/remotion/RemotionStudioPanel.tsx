import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Player } from '@remotion/player';
import { AIContentStudioVideo } from '../../../../remotion/src/composition/AIContentStudioVideo';
import {
  computeTotalFrames,
  type MotionCompositionProps,
} from '../../../../remotion/src/composition/types';
import { api, ApiClientError } from '../../api/client';
import type {
  ProductionModeType,
  RemotionMotionComposition,
  RemotionWorkspaceData,
  RenderOutputItem,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, Panel } from '../ui/Primitives';

interface Props {
  workspace: RemotionWorkspaceData;
  onRefresh: () => Promise<void>;
  onSuccess: (msg: string) => void;
}

const MODE_CARDS: Array<{
  id: ProductionModeType;
  label: string;
  desc: string;
  icon: string;
}> = [
  {
    id: 'MOTION_GRAPHICS',
    label: 'Motion Graphics (Remotion 2D)',
    desc: 'Hoạt hình vector 2D, parallax, nhân vật SVG, kinetic typography tiếng Việt & âm thanh đồng bộ.',
    icon: 'animation',
  },
  {
    id: 'CINEMATIC_AI',
    label: 'Cinematic AI + Đồ họa',
    desc: 'Kết hợp clip video từ Google Flow / Veo / Kling với tiêu đề động, phụ đề & nhạc nền.',
    icon: 'movie_filter',
  },
  {
    id: 'REAL_FOOTAGE',
    label: 'Real Footage + Đồ họa',
    desc: 'Dựng từ cảnh quay / ảnh thật bạn tải lên kèm lớp motion graphics và phụ đề tiếng Việt.',
    icon: 'video_camera_back',
  },
];

export function RemotionStudioPanel({ workspace, onRefresh, onSuccess }: Props) {
  const rec = workspace.composition_record;
  const [prodMode, setProdMode] = useState<ProductionModeType>(rec.production_mode);
  const [aspectRatio, setAspectRatio] = useState<'9:16' | '16:9'>(
    rec.aspect_ratio === '16:9' ? '16:9' : '9:16',
  );
  const [fps, setFps] = useState<30 | 60>(rec.fps === 60 ? 60 : 30);
  const [comp, setComp] = useState<RemotionMotionComposition>(rec.composition);
  const [selectedSceneIdx, setSelectedSceneIdx] = useState<number>(0);
  const [styleDirection, setStyleDirection] = useState(
    'Hoạt hình vector 2D điện ảnh, thành phố công nghệ, chuyển động mượt, kinetic typography tiếng Việt sắc nét',
  );
  const [renderTitle, setRenderTitle] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastRender, setLastRender] = useState<RenderOutputItem | null>(
    workspace.recent_remotion_renders[0] ?? null,
  );
  const footageInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setProdMode(workspace.composition_record.production_mode);
    setAspectRatio(workspace.composition_record.aspect_ratio === '16:9' ? '16:9' : '9:16');
    setFps(workspace.composition_record.fps === 60 ? 60 : 30);
    setComp(workspace.composition_record.composition);
    setSelectedSceneIdx((prev) =>
      prev < workspace.composition_record.composition.scenes.length ? prev : 0,
    );
    setLastRender(workspace.recent_remotion_renders[0] ?? null);
  }, [workspace]);

  const width = aspectRatio === '16:9' ? 1920 : 1080;
  const height = aspectRatio === '16:9' ? 1080 : 1920;

  const livePlayerProps = useMemo<MotionCompositionProps>(() => {
    return {
      ...(comp as unknown as MotionCompositionProps),
      production_mode: prodMode,
      width,
      height,
      fps,
    };
  }, [comp, prodMode, width, height, fps]);

  const totalFrames = useMemo(() => computeTotalFrames(livePlayerProps), [livePlayerProps]);
  const totalSec = (totalFrames / fps).toFixed(1);
  const activeScene = comp.scenes[selectedSceneIdx] ?? comp.scenes[0] ?? null;

  const updateActiveScene = (
    updater: (
      sc: RemotionMotionComposition['scenes'][number],
    ) => RemotionMotionComposition['scenes'][number],
  ) => {
    setComp((prev) => ({
      ...prev,
      scenes: prev.scenes.map((sc, idx) => (idx === selectedSceneIdx ? updater(sc) : sc)),
    }));
  };

  const handleGenerateConfig = async (useAi: boolean) => {
    setBusy(useAi ? 'ai_plan' : 'sync');
    setError(null);
    try {
      const updated = await api.generateRemotionConfig(workspace.project_id, {
        production_mode: prodMode,
        aspect_ratio: aspectRatio,
        fps,
        use_ai: useAi,
        style_direction: styleDirection.trim() || null,
      });
      setComp(updated.composition);
      await onRefresh();
      onSuccess(
        useAi
          ? `AI đã thiết kế cấu hình Remotion v${updated.version_no} cho ${updated.composition.scenes.length} phân cảnh.`
          : `Đã đồng bộ ${updated.composition.scenes.length} phân cảnh từ Storyboard sang Remotion (0 USD API).`,
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : 'Không thể tạo cấu hình Motion Graphics Remotion.',
      );
    } finally {
      setBusy(null);
    }
  };

  const handleSave = async () => {
    setBusy('save');
    setError(null);
    try {
      const saved = await api.saveRemotionComposition(workspace.project_id, {
        production_mode: prodMode,
        aspect_ratio: aspectRatio,
        fps,
        composition: { ...comp, production_mode: prodMode, width, height, fps },
      });
      setComp(saved.composition);
      await onRefresh();
      onSuccess(`Đã lưu cấu hình Remotion phiên bản v${saved.version_no}.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu cấu hình Remotion.');
    } finally {
      setBusy(null);
    }
  };

  const handleApprove = async () => {
    setBusy('approve');
    setError(null);
    try {
      await api.saveRemotionComposition(workspace.project_id, {
        production_mode: prodMode,
        aspect_ratio: aspectRatio,
        fps,
        composition: { ...comp, production_mode: prodMode, width, height, fps },
      });
      await api.approveRemotionComposition(
        workspace.project_id,
        'Đã duyệt cấu hình Motion Graphics Remotion trước khi render MP4',
      );
      await onRefresh();
      onSuccess('Đã phê duyệt cấu hình Remotion — sẵn sàng render MP4 hoàn chỉnh.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phê duyệt cấu hình.');
    } finally {
      setBusy(null);
    }
  };

  const handleUploadFootage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !activeScene) return;
    setBusy('footage');
    setError(null);
    try {
      const updated = await api.uploadRemotionFootage(
        workspace.project_id,
        activeScene.scene_id,
        file,
      );
      setProdMode('REAL_FOOTAGE');
      setComp(updated.composition);
      await onRefresh();
      onSuccess(`Đã gắn footage "${file.name}" vào cảnh ${activeScene.scene_code}.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải footage lên cảnh.');
    } finally {
      setBusy(null);
    }
  };

  const handleRenderMp4 = async () => {
    setBusy('render');
    setError(null);
    try {
      // Save latest edits right before headless render
      await api.saveRemotionComposition(workspace.project_id, {
        production_mode: prodMode,
        aspect_ratio: aspectRatio,
        fps,
        composition: { ...comp, production_mode: prodMode, width, height, fps },
      });
      const res = await api.renderRemotionVideo(workspace.project_id, {
        title: renderTitle.trim() || undefined,
        aspect_ratio: aspectRatio,
        fps,
        production_mode: prodMode,
      });
      setLastRender(res);
      await onRefresh();
      onSuccess(
        `Render MP4 bằng Remotion thành công (${res.target_width}×${res.target_height} @ ${Math.round(res.fps)}fps)! Đã lưu vào Thư viện video.`,
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : 'Lỗi trong quá trình render video bằng Remotion.',
      );
    } finally {
      setBusy(null);
    }
  };

  const toggleTrainActor = (enabled: boolean) => {
    updateActiveScene((sc) => {
      const existing = sc.actors ?? [];
      const filtered = existing.filter((a) => a.kind !== 'MOVING_TRAIN');
      if (enabled) {
        filtered.unshift({
          kind: 'MOVING_TRAIN',
          direction: 'LTR',
          speed: 1.15,
          track_y_pct: 66,
          style: 'METRO_CYBER',
        });
      }
      return { ...sc, actors: filtered };
    });
  };

  const setDevPose = (pose: string) => {
    updateActiveScene((sc) => {
      const existing = sc.actors ?? [];
      const filtered = existing.filter((a) => a.kind !== 'DEVELOPER_CHARACTER');
      if (pose !== 'NONE') {
        filtered.push({
          kind: 'DEVELOPER_CHARACTER',
          pose,
          position: 'BOTTOM_CENTER',
          scale: 1.0,
          mood: pose === 'DEPLOY_CELEBRATE' ? 'EXCITED' : pose === 'COFFEE_BREAK' ? 'HAPPY' : 'FOCUSED',
        });
      }
      return { ...sc, actors: filtered };
    });
  };

  const hasTrain = Boolean(activeScene?.actors?.some((a) => a.kind === 'MOVING_TRAIN'));
  const currentDevPose =
    (activeScene?.actors?.find((a) => a.kind === 'DEVELOPER_CHARACTER')?.pose as string | undefined) ??
    'NONE';

  return (
    <div className="flex flex-col gap-gutter-xl">
      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* Top Runtime Status & Production Mode Selector */}
      <Panel className="p-gutter-lg flex flex-col gap-4 border-primary/40">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={workspace.runtime.ready_to_render ? 'success' : 'warning'}>
                {workspace.runtime.ready_to_render
                  ? `Remotion ${workspace.runtime.remotion_version ?? '4.x'} sẵn sàng`
                  : 'Thiếu môi trường Remotion'}
              </Badge>
              <Badge tone="secondary">Node {workspace.runtime.node_version ?? 'N/A'}</Badge>
              <Badge tone={rec.approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                {rec.approval_status === 'APPROVED'
                  ? `Đã duyệt · v${rec.version_no}`
                  : `Bản nháp · v${rec.version_no}`}
              </Badge>
            </div>
            <h2 className="font-headline text-title-lg text-on-panel">
              Remotion Video Production Engine (M10)
            </h2>
            <p className="font-body text-body-xs text-on-surface-muted">
              {workspace.runtime.license_note}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => handleGenerateConfig(false)}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface disabled:opacity-50"
            >
              <Icon name="sync" className="text-[17px]" />
              <span>{busy === 'sync' ? 'Đang đồng bộ...' : 'Đồng bộ Storyboard (0 API)'}</span>
            </button>
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => handleGenerateConfig(true)}
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="auto_awesome" className="text-[17px]" />
              <span>{busy === 'ai_plan' ? 'Gemini đang thiết kế...' : 'AI thiết kế Motion (Gemini)'}</span>
            </button>
          </div>
        </div>

        {/* 3 Production Modes */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {MODE_CARDS.map((card) => {
            const active = prodMode === card.id;
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => setProdMode(card.id)}
                className={`text-left p-3 rounded-md border transition-colors flex flex-col gap-1 ${
                  active
                    ? 'bg-primary/15 border-primary text-on-surface'
                    : 'bg-elevated/60 border-border text-on-surface-muted hover:border-primary/50'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Icon
                    name={card.icon}
                    className={`text-[19px] ${active ? 'text-primary' : 'text-on-surface-muted'}`}
                  />
                  <span className="font-label text-label-md text-on-surface">{card.label}</span>
                </div>
                <span className="font-body text-body-xs text-on-surface-muted">{card.desc}</span>
              </button>
            );
          })}
        </div>

        {/* Format, FPS, and AI Style Direction */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-3 flex flex-col gap-1">
            <label className="font-label text-label-xs text-on-surface-muted">Độ phân giải</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as '9:16' | '16:9')}
              className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-sm text-on-surface"
            >
              <option value="9:16">1080×1920 · 9:16 Dọc (TikTok / Shorts)</option>
              <option value="16:9">1920×1080 · 16:9 Ngang (YouTube)</option>
            </select>
          </div>
          <div className="md:col-span-2 flex flex-col gap-1">
            <label className="font-label text-label-xs text-on-surface-muted">Tốc độ khung hình</label>
            <select
              value={fps}
              onChange={(e) => setFps(Number(e.target.value) === 60 ? 60 : 30)}
              className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-sm text-on-surface"
            >
              <option value={30}>30 FPS (Chuẩn)</option>
              <option value={60}>60 FPS (Siêu mượt)</option>
            </select>
          </div>
          <div className="md:col-span-7 flex flex-col gap-1">
            <label className="font-label text-label-xs text-on-surface-muted">
              Định hướng phong cách Motion (dùng khi bấm AI thiết kế)
            </label>
            <input
              type="text"
              value={styleDirection}
              onChange={(e) => setStyleDirection(e.target.value)}
              className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
            />
          </div>
        </div>
      </Panel>

      {/* Main Split: Live Remotion Player (Left 5) + Scene Editor & Render Controls (Right 7) */}
      <div className="grid grid-cols-12 gap-gutter-xl items-start">
        {/* Left: Live Interactive Remotion Player */}
        <Panel className="col-span-12 xl:col-span-5 p-gutter-lg flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-headline text-title-md text-on-panel">
                Xem trước trực tiếp (Remotion Player)
              </h3>
              <p className="font-mono text-mono-xs text-on-surface-muted">
                {width}×{height} · {fps}fps · {totalSec}s ({totalFrames} frames)
              </p>
            </div>
            <Badge tone="secondary">Khớp 1:1 khi xuất MP4</Badge>
          </div>

          <div
            className="w-full rounded-md overflow-hidden border border-border bg-black flex items-center justify-center"
            style={{
              maxHeight: aspectRatio === '9:16' ? '640px' : '380px',
            }}
          >
            <Player
              component={AIContentStudioVideo}
              inputProps={livePlayerProps}
              durationInFrames={totalFrames}
              fps={fps}
              compositionWidth={width}
              compositionHeight={height}
              controls
              loop
              style={{
                width: aspectRatio === '9:16' ? '340px' : '100%',
                aspectRatio: aspectRatio === '9:16' ? '9 / 16' : '16 / 9',
                maxHeight: aspectRatio === '9:16' ? '605px' : '360px',
              }}
            />
          </div>

          {/* Audio & Subtitle Global Controls */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-border">
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">
                Giọng đọc (Voiceover)
              </label>
              <select
                value={comp.audio.voiceover_url ?? ''}
                onChange={(e) =>
                  setComp((prev) => ({
                    ...prev,
                    audio: { ...prev.audio, voiceover_url: e.target.value || null },
                  }))
                }
                className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-xs text-on-surface"
              >
                <option value="">-- Không dùng giọng đọc --</option>
                {workspace.available_voiceovers.map((v) => (
                  <option key={v.id} value={v.url ?? ''}>
                    {v.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">
                Nhạc nền (Auto-ducking)
              </label>
              <select
                value={comp.audio.music_url ?? ''}
                onChange={(e) =>
                  setComp((prev) => ({
                    ...prev,
                    audio: { ...prev.audio, music_url: e.target.value || null },
                  }))
                }
                className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-xs text-on-surface"
              >
                <option value="">-- Không dùng nhạc nền --</option>
                {workspace.available_music.map((m) => (
                  <option key={m.id} value={m.url ?? ''}>
                    {m.title}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <label className="inline-flex items-center gap-2 font-body text-body-xs text-on-surface cursor-pointer">
              <input
                type="checkbox"
                checked={comp.subtitles.enabled}
                onChange={(e) =>
                  setComp((prev) => ({
                    ...prev,
                    subtitles: { ...prev.subtitles, enabled: e.target.checked },
                  }))
                }
              />
              <span>Hiển thị phụ đề động tiếng Việt</span>
            </label>
            <select
              value={comp.subtitles.style ?? 'KARAOKE_PILL'}
              onChange={(e) =>
                setComp((prev) => ({
                  ...prev,
                  subtitles: {
                    ...prev.subtitles,
                    style: e.target.value as 'KARAOKE_PILL' | 'CINEMATIC_BAR' | 'MINIMAL_BOTTOM',
                  },
                }))
              }
              className="h-8 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
            >
              <option value="KARAOKE_PILL">Kiểu Karaoke Pill</option>
              <option value="CINEMATIC_BAR">Thanh Điện ảnh</option>
              <option value="MINIMAL_BOTTOM">Tối giản</option>
            </select>
          </div>
        </Panel>

        {/* Right: Scene-Level Editor & Final MP4 Render */}
        <div className="col-span-12 xl:col-span-7 flex flex-col gap-gutter-lg">
          <Panel className="p-gutter-lg flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-headline text-title-md text-on-panel">
                Chỉnh sửa theo từng phân cảnh ({comp.scenes.length} cảnh)
              </h3>
              <span className="font-mono text-mono-xs text-on-surface-muted">
                Cập nhật trực tiếp lên trình xem trước
              </span>
            </div>

            {/* Scene selector pills */}
            <div className="flex flex-wrap gap-2">
              {comp.scenes.map((sc, idx) => (
                <button
                  key={`${sc.scene_id}-${idx}`}
                  type="button"
                  onClick={() => setSelectedSceneIdx(idx)}
                  className={`px-3 py-1.5 rounded border font-label text-label-sm transition-colors ${
                    idx === selectedSceneIdx
                      ? 'bg-primary text-on-primary border-primary'
                      : 'bg-elevated text-on-surface-muted border-border hover:text-on-surface'
                  }`}
                >
                  {sc.scene_code} · {sc.duration_sec}s
                </button>
              ))}
            </div>

            {activeScene && (
              <div className="flex flex-col gap-3 pt-2 border-t border-border">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">
                      Tiêu đề Kinetic Typography (tiếng Việt)
                    </label>
                    <input
                      type="text"
                      value={activeScene.typography.headline}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          typography: { ...sc.typography, headline: e.target.value },
                        }))
                      }
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">
                      Phụ đề ngắn / Kicker
                    </label>
                    <input
                      type="text"
                      value={activeScene.typography.subheadline ?? ''}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          typography: { ...sc.typography, subheadline: e.target.value },
                        }))
                      }
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">Bối cảnh 2D</label>
                    <select
                      value={activeScene.backdrop.type}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          backdrop: {
                            ...sc.backdrop,
                            type: e.target.value as typeof sc.backdrop.type,
                          },
                        }))
                      }
                      className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                    >
                      <option value="TECH_CITY">Thành phố công nghệ</option>
                      <option value="SUBWAY_TRAIN">Toa tàu Metro</option>
                      <option value="DEV_WORKSPACE">Bàn làm việc Dev</option>
                      <option value="DATA_GRID">Lưới dữ liệu Cyber</option>
                      <option value="COSMOS_GRADIENT">Vũ trụ điện ảnh</option>
                      <option value="FOOTAGE_ONLY">Chỉ nền Video/Ảnh</option>
                    </select>
                  </div>

                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">Ánh sáng / Giờ</label>
                    <select
                      value={activeScene.backdrop.time_of_day}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          backdrop: {
                            ...sc.backdrop,
                            time_of_day: e.target.value as typeof sc.backdrop.time_of_day,
                          },
                        }))
                      }
                      className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                    >
                      <option value="DAWN">Bình minh (Dawn)</option>
                      <option value="DAY">Ban ngày (Day)</option>
                      <option value="SUNSET">Hoàng hôn (Sunset)</option>
                      <option value="NEON_NIGHT">Đêm Neon</option>
                      <option value="NIGHT">Đêm sâu (Night)</option>
                    </select>
                  </div>

                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">Hiệu ứng chữ</label>
                    <select
                      value={activeScene.typography.animation ?? 'WORD_POP'}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          typography: {
                            ...sc.typography,
                            animation: e.target.value as typeof sc.typography.animation,
                          },
                        }))
                      }
                      className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                    >
                      <option value="WORD_POP">Word Pop</option>
                      <option value="SPRING_UP">Spring Up</option>
                      <option value="SLIDE_SPLIT">Slide Split</option>
                      <option value="TYPEWRITER">Typewriter</option>
                    </select>
                  </div>

                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">Thời lượng (s)</label>
                    <input
                      type="number"
                      min={1.5}
                      max={30}
                      step={0.5}
                      value={activeScene.duration_sec}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          duration_sec: Math.max(1.5, Number(e.target.value) || 4),
                        }))
                      }
                      className="h-9 px-2.5 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">
                      Nhân vật lập trình viên 2D
                    </label>
                    <select
                      value={currentDevPose}
                      onChange={(e) => setDevPose(e.target.value)}
                      className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                    >
                      <option value="NONE">Ẩn nhân vật</option>
                      <option value="COMMUTE">Đi tàu buổi sáng</option>
                      <option value="CODING">Đang lập trình</option>
                      <option value="COFFEE_BREAK">Uống cà phê nghỉ nhịp</option>
                      <option value="DEBUGGING">Sửa lỗi (Debugging)</option>
                      <option value="DEPLOY_CELEBRATE">Ăn mừng Deploy</option>
                      <option value="WALKING">Đi bộ thành phố</option>
                    </select>
                  </div>

                  <label className="inline-flex items-center gap-2 font-body text-body-xs text-on-surface pt-4 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={hasTrain}
                      onChange={(e) => toggleTrainActor(e.target.checked)}
                    />
                    <span>Đoàn tàu chuyển động (Parallax)</span>
                  </label>

                  <div className="flex flex-col gap-1">
                    <label className="font-label text-label-xs text-on-surface-muted">
                      Chuyển cảnh (Transition)
                    </label>
                    <select
                      value={activeScene.transition_in ?? 'FADE'}
                      onChange={(e) =>
                        updateActiveScene((sc) => ({
                          ...sc,
                          transition_in: e.target.value as typeof sc.transition_in,
                        }))
                      }
                      className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                    >
                      <option value="FADE">Mờ dần (Fade)</option>
                      <option value="SLIDE_LEFT">Trượt trái (Slide)</option>
                      <option value="SLIDE_UP">Trượt lên</option>
                      <option value="ZOOM_IN">Thu phóng (Zoom)</option>
                      <option value="WIPE">Quét ngang (Wipe)</option>
                      <option value="CUT">Cắt thẳng (Cut)</option>
                    </select>
                  </div>
                </div>

                {/* Real Footage / AI Clip Overlay Attachment */}
                <div className="p-3 rounded bg-elevated/70 border border-border flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-col">
                    <span className="font-label text-label-xs text-on-surface">
                      Lớp Media nền (Cinematic AI / Real Footage)
                    </span>
                    <span className="font-mono text-mono-xs text-on-surface-muted">
                      {activeScene.media_layer?.asset_url
                        ? `Đang gắn ${activeScene.media_layer.media_type}: ${activeScene.media_layer.asset_url}`
                        : 'Chưa gắn video/ảnh nền — đang dùng hoạt hình vector 2D Remotion.'}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      ref={footageInputRef}
                      type="file"
                      accept=".mp4,.mov,.webm,.mkv,.png,.jpg,.jpeg,.webp"
                      onChange={handleUploadFootage}
                      className="hidden"
                    />
                    <button
                      type="button"
                      disabled={busy !== null}
                      onClick={() => footageInputRef.current?.click()}
                      className="inline-flex items-center gap-1.5 h-8 px-3 rounded bg-background border border-border hover:border-secondary font-label text-label-xs text-on-surface"
                    >
                      <Icon name="upload_file" className="text-[16px]" />
                      <span>{busy === 'footage' ? 'Đang tải...' : 'Tải Real Footage lên cảnh'}</span>
                    </button>
                    {activeScene.media_layer?.asset_url && (
                      <button
                        type="button"
                        onClick={() =>
                          updateActiveScene((sc) => ({
                            ...sc,
                            media_layer: { media_type: 'NONE', asset_url: null },
                            backdrop: { ...sc.backdrop, type: 'TECH_CITY' },
                          }))
                        }
                        className="h-8 px-2.5 rounded bg-background border border-border text-on-surface-muted hover:text-error font-label text-label-xs"
                      >
                        Gỡ nền
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}
          </Panel>

          {/* Final Approval & Real Headless MP4 Render */}
          <Panel className="p-gutter-lg flex flex-col gap-4 border-success/40">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-headline text-title-md text-on-panel">
                  Phê duyệt & Xuất MP4 hoàn chỉnh bằng Remotion
                </h3>
                <p className="font-body text-body-xs text-on-surface-muted">
                  Render thực tế bằng Headless Chromium + H.264/AAC lưu thẳng vào Thư viện video.
                </p>
              </div>
              <Badge tone="success">
                {width}×{height} · {fps}fps
              </Badge>
            </div>

            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">
                Tên bản xuất MP4 (tùy chọn)
              </label>
              <input
                type="text"
                placeholder={`${workspace.project_title} (Remotion ${aspectRatio} · ${fps}fps)`}
                value={renderTitle}
                onChange={(e) => setRenderTitle(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 h-10 px-4 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface disabled:opacity-50"
              >
                <Icon name="save" className="text-[18px]" />
                <span>{busy === 'save' ? 'Đang lưu...' : 'Lưu chỉnh sửa'}</span>
              </button>
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleApprove}
                className="inline-flex items-center gap-1.5 h-10 px-4 rounded bg-success-container text-on-success-container border border-success/40 font-label text-label-md hover:opacity-90 disabled:opacity-50"
              >
                <Icon name="verified" className="text-[18px]" />
                <span>{busy === 'approve' ? 'Đang duyệt...' : 'Duyệt cấu hình Motion'}</span>
              </button>
              <button
                type="button"
                disabled={busy !== null || !workspace.runtime.ready_to_render}
                onClick={handleRenderMp4}
                className="inline-flex items-center gap-2 h-10 px-5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-50"
              >
                <Icon name="movie_creation" className="text-[19px]" />
                <span>
                  {busy === 'render'
                    ? 'Đang render MP4 bằng Remotion...'
                    : 'Render MP4 bằng Remotion'}
                </span>
              </button>
            </div>

            {lastRender && (
              <div className="p-3 rounded bg-background border border-border flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-col">
                  <span className="font-label text-label-sm text-on-surface">
                    Bản render Remotion gần nhất: {lastRender.title}
                  </span>
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    {lastRender.target_width}×{lastRender.target_height} · {Math.round(lastRender.fps)}fps ·{' '}
                    {(lastRender.size_bytes / (1024 * 1024)).toFixed(2)} MB
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {lastRender.video_url && (
                    <a
                      href={lastRender.video_url}
                      download
                      className="inline-flex items-center gap-1 h-8 px-3 rounded bg-secondary-container text-on-secondary-container font-label text-label-xs"
                    >
                      <Icon name="download" className="text-[15px]" />
                      <span>Tải MP4</span>
                    </a>
                  )}
                  <Link
                    to="/video-library"
                    className="inline-flex items-center gap-1 h-8 px-3 rounded bg-elevated border border-border font-label text-label-xs text-on-surface hover:border-primary"
                  >
                    <span>Mở Thư viện video →</span>
                  </Link>
                </div>
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
