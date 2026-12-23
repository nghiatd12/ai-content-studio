import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, ApiClientError } from '../../api/client';
import type {
  BillingSource,
  FlowBatchImportResponseData,
  FlowBridgeWorkspaceData,
  FlowProjectExportData,
  FlowScenePackageExportData,
  TakeoutArchiveImportData,
} from '../../types/api';
import { Badge, EmptyState, Icon, Panel } from '../ui/Primitives';

function formatMs(ms: number | null): string {
  if (!ms || ms <= 0) return '00:00';
  const sec = Math.floor(ms / 1000);
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
}

const BILLING_BADGE: Record<string, { label: string; tone: 'success' | 'primary' | 'warning' }> = {
  SUBSCRIPTION_CREDITS: { label: 'Google AI Pro (0$ API)', tone: 'success' },
  API_BILLING: { label: 'API Billing', tone: 'primary' },
  EXTERNAL_PAID_CREDITS: { label: 'External Credits', tone: 'warning' },
};

interface Props {
  workspace: FlowBridgeWorkspaceData;
  onRefresh: () => Promise<void>;
  onSwitchToRender: () => void;
  onError: (msg: string) => void;
  onSuccess: (msg: string) => void;
}

export function GoogleFlowBridgePanel({
  workspace,
  onRefresh,
  onSwitchToRender,
  onError,
  onSuccess,
}: Props) {
  const [selectedSceneId, setSelectedSceneId] = useState<string>(workspace.scenes[0]?.scene_id ?? '');
  const [copiedSceneId, setCopiedSceneId] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const [projectExport, setProjectExport] = useState<FlowProjectExportData | null>(null);
  const [sceneExport, setSceneExport] = useState<FlowScenePackageExportData | null>(null);

  // Batch MP4 Import controls
  const [importTargetScene, setImportTargetScene] = useState<string>(''); // empty = Auto-match SC-01/SC-02
  const [importBillingSource, setImportBillingSource] = useState<BillingSource>('SUBSCRIPTION_CREDITS');
  const [importModelLabel, setImportModelLabel] = useState('google-flow-veo-pro');
  const [importPromptNote, setImportPromptNote] = useState('');
  const [batchResult, setBatchResult] = useState<FlowBatchImportResponseData | null>(null);
  const batchFileInputRef = useRef<HTMLInputElement | null>(null);

  // Google Takeout / Flow ZIP Archive Import controls
  const [takeoutResult, setTakeoutResult] = useState<TakeoutArchiveImportData | null>(null);
  const takeoutInputRef = useRef<HTMLInputElement | null>(null);

  const activeScene =
    workspace.scenes.find((s) => s.scene_id === selectedSceneId) ?? workspace.scenes[0] ?? null;
  const filteredTakes = activeScene
    ? workspace.takes.filter((t) => t.scene_id === activeScene.scene_id)
    : workspace.takes;

  const handleCopyPrompt = async (sceneId: string, prompt: string) => {
    try {
      await navigator.clipboard.writeText(prompt);
      setCopiedSceneId(sceneId);
      setTimeout(() => setCopiedSceneId(null), 2000);
    } catch {
      onError('Trình duyệt không cho phép truy cập clipboard tự động. Hãy bôi đen và Ctrl+C.');
    }
  };

  const handleExportProject = async () => {
    setBusy('export_all');
    try {
      const res = await api.exportFlowProjectPackage(workspace.project_id);
      setProjectExport(res);
      onSuccess(
        `Đã xuất trọn bộ gói Flow cho ${res.scenes_exported} phân cảnh (${res.filename}).`,
      );
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể xuất gói toàn dự án.');
    } finally {
      setBusy(null);
    }
  };

  const handleExportScene = async (sceneId: string) => {
    setBusy(`export_${sceneId}`);
    try {
      const res = await api.exportFlowScenePackage(workspace.project_id, sceneId);
      setSceneExport(res);
      onSuccess(`Đã xuất gói Google Flow cho ${res.scene_code} (${res.filename}).`);
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể xuất gói phân cảnh.');
    } finally {
      setBusy(null);
    }
  };

  const handleBatchImportFiles = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const fileList = e.target.files ? Array.from(e.target.files) : [];
    e.target.value = '';
    if (fileList.length === 0) return;
    setBusy('batch_import');
    try {
      const res = await api.importFlowVideosBatch(workspace.project_id, fileList, {
        scene_id: importTargetScene || null,
        prompt_used: importPromptNote.trim() || undefined,
        source_model: importModelLabel.trim() || undefined,
        billing_source: importBillingSource,
      });
      setBatchResult(res);
      await onRefresh();
      onSuccess(
        `Đã nhập ${res.imported_count}/${fileList.length} video clip từ Google Flow (${
          res.billing_source === 'SUBSCRIPTION_CREDITS' ? 'Google AI Pro · 0 USD phí API' : res.billing_source
        }). Giữ nguyên ${res.preserved_approved_takes} clip đã duyệt.`,
      );
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể nhập hàng loạt clip video.');
    } finally {
      setBusy(null);
    }
  };

  const handleTakeoutArchiveUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setBusy('takeout_import');
    try {
      const res = await api.importTakeoutArchive(workspace.project_id, file, {
        default_scene_id: importTargetScene || activeScene?.scene_id || null,
        billing_source: importBillingSource,
      });
      setTakeoutResult(res);
      await onRefresh();
      onSuccess(
        `Đã phân tích archive ${res.archive_filename}: nhập ${res.imported_videos.length} video, ${res.imported_images.length} ảnh (${res.unrecognized_entries.length} tệp không nhận diện).`,
      );
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể phân tích tệp ZIP Google Takeout.');
    } finally {
      setBusy(null);
    }
  };

  const handleUpdateTake = async (
    takeId: string,
    patch: {
      status?: 'READY' | 'SELECTED' | 'REJECTED';
      is_favorite?: boolean;
      approval_locked?: boolean;
      billing_source?: BillingSource;
    },
  ) => {
    setBusy(`take_${takeId}`);
    try {
      await api.updateVideoTake(workspace.project_id, takeId, patch);
      await onRefresh();
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật bản quay (take).');
    } finally {
      setBusy(null);
    }
  };

  const handleDeleteTake = async (takeId: string) => {
    setBusy(`del_${takeId}`);
    try {
      await api.deleteVideoTake(workspace.project_id, takeId);
      await onRefresh();
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : 'Không thể xóa bản quay.');
    } finally {
      setBusy(null);
    }
  };

  if (workspace.scenes.length === 0) {
    return (
      <EmptyState
        icon="move_up"
        title="Chưa có phân cảnh nào cho Google Flow Bridge"
        description="Hãy tạo phân cảnh trong Studio phân cảnh trước để hệ thống tự động chuẩn bị prompt, ảnh tham chiếu, nhân vật và xuất Flow Generation Package."
        action={
          <Link
            to={`/storyboard-studio?projectId=${workspace.project_id}`}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
          >
            <Icon name="view_carousel" className="text-[18px]" />
            <span>Mở Studio phân cảnh</span>
          </Link>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-gutter-lg">
      <input
        ref={batchFileInputRef}
        type="file"
        multiple
        accept="video/mp4,video/quicktime,video/webm,.mkv"
        className="hidden"
        onChange={handleBatchImportFiles}
      />
      <input
        ref={takeoutInputRef}
        type="file"
        accept=".zip,application/zip"
        className="hidden"
        onChange={handleTakeoutArchiveUpload}
      />

      {/* Hero Strategy & Official Google Flow Launcher Banner */}
      <Panel className="p-gutter-xl border-secondary/50 flex flex-col gap-3">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1.5 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="success">Luồng chính · Google AI Pro Subscription</Badge>
              <Badge tone="secondary">GoogleFlowManualProvider · 0 USD phí API</Badge>
              <Badge tone="neutral" mono>
                {workspace.subscription_takes_count} clip Pro đã nhập
              </Badge>
            </div>
            <h2 className="font-headline text-headline-md text-on-surface">
              Google Flow Bridge (Human-in-the-loop)
            </h2>
            <p className="font-body text-body-sm text-on-surface-muted">
              {workspace.limitation_notice}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleExportProject}
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary text-on-secondary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
            >
              <Icon name="folder_zip" className="text-[18px]" />
              <span>
                {busy === 'export_all'
                  ? 'Đang đóng gói...'
                  : `Xuất toàn bộ ${workspace.scenes.length} cảnh (ZIP)`}
              </span>
            </button>

            <a
              href={workspace.flow_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
            >
              <Icon name="open_in_new" className="text-[17px]" />
              <span>Mở Google Flow</span>
            </a>

            <button
              type="button"
              onClick={onSwitchToRender}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-success text-on-success font-label text-label-md hover:opacity-90"
            >
              <Icon name="movie_creation" className="text-[17px]" />
              <span>Ghép &amp; Render FFmpeg →</span>
            </button>
          </div>
        </div>

        {projectExport && (
          <div className="p-3 rounded bg-background border border-secondary/40 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-col gap-0.5">
              <span className="font-mono text-mono-sm text-secondary">
                {projectExport.filename} ({projectExport.scenes_exported} cảnh ·{' '}
                {projectExport.total_reference_files} ảnh tham chiếu)
              </span>
              <span className="font-body text-body-sm text-on-surface-muted">
                {projectExport.instructions[0]}
              </span>
            </div>
            <a
              href={projectExport.download_url}
              download={projectExport.filename}
              className="px-3.5 py-1.5 rounded bg-secondary text-on-secondary font-label text-label-md"
            >
              Tải trọn bộ ZIP
            </a>
          </div>
        )}
      </Panel>

      {/* Main 12-col Bridge Workspace */}
      <div className="grid grid-cols-12 gap-gutter-xl items-start">
        {/* Left 7 cols: Scene Selector + Prepared Flow Package + Multiple Takes */}
        <div className="col-span-12 xl:col-span-7 flex flex-col gap-gutter-lg">
          {/* Scene Selector Strip */}
          <Panel className="p-4 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h3 className="font-headline text-title-md text-on-surface">
                1. Chọn phân cảnh chuẩn bị tài nguyên cho Flow ({workspace.scenes.length} cảnh)
              </h3>
              <span className="font-mono text-mono-xs text-on-surface-muted">
                {workspace.scenes.filter((s) => s.selected_take_id).length}/{workspace.scenes.length}{' '}
                cảnh đã chọn take
              </span>
            </div>
            <div className="flex gap-2 overflow-x-auto pb-1">
              {workspace.scenes.map((sc) => {
                const active = sc.scene_id === activeScene?.scene_id;
                return (
                  <button
                    key={sc.scene_id}
                    type="button"
                    onClick={() => {
                      setSelectedSceneId(sc.scene_id);
                      setSceneExport(null);
                    }}
                    className={`p-2.5 rounded border text-left min-w-[168px] shrink-0 flex flex-col gap-1 transition-colors ${
                      active
                        ? 'bg-primary-container border-primary'
                        : 'bg-elevated border-border hover:border-primary/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-mono text-mono-xs text-on-surface">{sc.scene_code}</span>
                      <div className="flex items-center gap-1">
                        {sc.has_locked_approved_take && (
                          <Icon name="lock" className="text-success text-[13px]" />
                        )}
                        <Badge tone={sc.selected_take_id ? 'success' : 'neutral'} mono>
                          {sc.takes_count} take
                        </Badge>
                      </div>
                    </div>
                    <span className="font-body text-body-sm text-on-surface truncate">
                      {sc.scene_title}
                    </span>
                  </button>
                );
              })}
            </div>
          </Panel>

          {/* Active Scene Flow Package Card */}
          {activeScene && (
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-border">
                <div className="flex flex-col gap-1">
                  <div className="flex items-center gap-2">
                    <Badge tone="primary" mono>
                      {activeScene.scene_code}
                    </Badge>
                    <h3 className="font-headline text-title-lg text-on-panel">
                      {activeScene.scene_title}
                    </h3>
                  </div>
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    Tỷ lệ {activeScene.aspect_ratio} · Thời lượng {activeScene.duration_sec}s ·{' '}
                    {activeScene.camera_notes || 'Tiêu chuẩn'}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleCopyPrompt(activeScene.scene_id, activeScene.prepared_prompt)}
                    className="h-8 px-3 inline-flex items-center gap-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
                  >
                    <Icon
                      name={copiedSceneId === activeScene.scene_id ? 'check' : 'content_copy'}
                      className="text-[15px]"
                    />
                    <span>
                      {copiedSceneId === activeScene.scene_id ? 'Đã sao chép!' : 'Sao chép Prompt'}
                    </span>
                  </button>
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={() => handleExportScene(activeScene.scene_id)}
                    className="h-8 px-3 inline-flex items-center gap-1.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-sm"
                  >
                    <Icon name="archive" className="text-[15px]" />
                    <span>Xuất gói {activeScene.scene_code} (ZIP)</span>
                  </button>
                </div>
              </div>

              {/* Model recommendation */}
              <div className="p-3 rounded bg-elevated border border-border flex items-start gap-2 text-body-sm">
                <Icon name="tips_and_updates" className="text-secondary text-[17px] mt-0.5 shrink-0" />
                <span className="text-on-surface">{activeScene.model_recommendation}</span>
              </div>

              {/* Copyable Prepared Prompt */}
              <div className="flex flex-col gap-1">
                <span className="font-label text-label-sm text-secondary">
                  Prompt chuẩn hóa cho Google Flow (đã gộp góc máy, ánh sáng &amp; hồ sơ Bible khóa)
                </span>
                <pre className="p-3 rounded bg-background border border-border font-mono text-mono-xs text-on-surface whitespace-pre-wrap">
                  {activeScene.prepared_prompt}
                </pre>
              </div>

              {/* Image & Character References Strip */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 rounded bg-background border border-border flex flex-col gap-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Ảnh tham chiếu cảnh &amp; bối cảnh ({activeScene.image_references.length})
                  </span>
                  {activeScene.image_references.length === 0 ? (
                    <span className="font-body text-body-sm text-on-surface-muted">
                      Chưa gắn ảnh khung hình. Có thể tải ảnh ở Studio hình ảnh hoặc chạy Text-to-Video trên Flow.
                    </span>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {activeScene.image_references.map((r) => (
                        <a
                          key={r.asset_id}
                          href={r.url}
                          download
                          title={`Tải ảnh: ${r.label}`}
                          className="w-24 rounded overflow-hidden border border-border hover:border-secondary flex flex-col bg-panel"
                        >
                          <img src={r.url} alt={r.label} className="w-full h-14 object-cover" />
                          <span className="p-1 text-[10px] text-on-surface-muted truncate">
                            {r.label}
                          </span>
                        </a>
                      ))}
                    </div>
                  )}
                </div>

                <div className="p-3 rounded bg-background border border-border flex flex-col gap-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Nhân vật tham chiếu (Character Bible: {activeScene.character_references.length})
                  </span>
                  {activeScene.character_references.length === 0 ? (
                    <span className="font-body text-body-sm text-on-surface-muted">
                      Chưa khai báo Character Bible cho dự án.
                    </span>
                  ) : (
                    <div className="flex flex-col gap-1.5">
                      {activeScene.character_references.map((ch) => (
                        <div key={ch.bible_id} className="flex items-center gap-2">
                          {ch.reference_image_url ? (
                            <img
                              src={ch.reference_image_url}
                              alt={ch.name}
                              className="w-9 h-9 rounded object-cover border border-border shrink-0"
                            />
                          ) : (
                            <div className="w-9 h-9 rounded bg-elevated border border-border flex items-center justify-center shrink-0">
                              <Icon name="person" className="text-[16px] text-primary" />
                            </div>
                          )}
                          <div className="min-w-0">
                            <span className="font-label text-label-sm text-on-surface block truncate">
                              {ch.name} {ch.locked ? '🔒' : ''}
                            </span>
                            <span className="font-body text-[11px] text-on-surface-muted block truncate">
                              {ch.costume || ch.description}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {sceneExport && (
                <div className="p-3 rounded bg-secondary-container/40 border border-secondary/40 flex flex-col gap-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-mono-sm text-secondary">
                      {sceneExport.filename}
                    </span>
                    <a
                      href={sceneExport.download_url}
                      download={sceneExport.filename}
                      className="px-3 py-1 rounded bg-secondary text-on-secondary font-label text-label-sm"
                    >
                      Tải gói ZIP cảnh
                    </a>
                  </div>
                  <ol className="list-decimal list-inside font-body text-body-sm text-on-surface-muted flex flex-col gap-0.5">
                    {sceneExport.instructions.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                </div>
              )}
            </Panel>
          )}

          {/* Multiple Takes Grid for Active Scene */}
          <Panel className="p-gutter-xl flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h3 className="font-headline text-title-md text-on-surface">
                3. Bản quay (Takes) của {activeScene?.scene_code ?? 'dự án'} ({filteredTakes.length})
              </h3>
              <span className="font-body text-body-sm text-on-surface-muted">
                Clip đã khóa bảo vệ sẽ không bao giờ bị ghi đè khi nhập thêm video mới.
              </span>
            </div>

            {filteredTakes.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-muted py-4 text-center">
                Chưa có clip nào cho {activeScene?.scene_code}. Sau khi tạo trên Google Flow, hãy nhập clip ở cột bên phải.
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {filteredTakes.map((tk) => {
                  const bill = BILLING_BADGE[tk.billing_source ?? 'SUBSCRIPTION_CREDITS'] ?? BILLING_BADGE.SUBSCRIPTION_CREDITS;
                  const locked = Boolean(tk.approval_locked);
                  return (
                    <div
                      key={tk.id}
                      className={`rounded-md overflow-hidden bg-background border flex flex-col ${
                        tk.status === 'SELECTED'
                          ? 'border-success ring-1 ring-success/50'
                          : 'border-border'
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
                            Không có video
                          </div>
                        )}
                      </div>
                      <div className="p-3 flex flex-col gap-2">
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="font-mono text-mono-sm text-on-surface">
                            Take #{tk.take_no}
                          </span>
                          <div className="flex flex-wrap items-center gap-1">
                            <Badge tone={bill.tone}>{bill.label}</Badge>
                            {locked && <Badge tone="success">Đã khóa</Badge>}
                            {tk.status === 'SELECTED' && !locked && (
                              <Badge tone="success">Đang chọn</Badge>
                            )}
                          </div>
                        </div>

                        <span className="font-mono text-mono-xs text-on-surface-muted">
                          {tk.width && tk.height ? `${tk.width}×${tk.height}` : '—'} ·{' '}
                          {formatMs(tk.duration_ms)} · {tk.model}
                        </span>

                        {tk.prompt && (
                          <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                            {tk.prompt}
                          </p>
                        )}

                        <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-border">
                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleUpdateTake(tk.id, { status: 'SELECTED' })}
                            className="px-2.5 py-1 rounded bg-success text-on-success font-label text-label-sm disabled:opacity-40"
                          >
                            Chọn take cuối
                          </button>

                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() =>
                              handleUpdateTake(tk.id, {
                                approval_locked: !locked,
                                ...(locked ? {} : { status: 'SELECTED' }),
                              })
                            }
                            className={`px-2 py-1 rounded border font-label text-label-sm ${
                              locked
                                ? 'bg-success-container text-on-success-container border-success/40'
                                : 'bg-elevated text-on-surface border-border hover:border-success'
                            }`}
                          >
                            {locked ? 'Mở khóa' : 'Duyệt & Khóa'}
                          </button>

                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleUpdateTake(tk.id, { is_favorite: !tk.is_favorite })}
                            className={`px-2 py-1 rounded border font-label text-label-sm ${
                              tk.is_favorite
                                ? 'bg-[#36270B] text-[#F6C86E] border-warning/40'
                                : 'bg-elevated text-on-surface-muted border-border'
                            }`}
                          >
                            ★
                          </button>

                          {!locked && (
                            <button
                              type="button"
                              disabled={busy !== null}
                              onClick={() => handleDeleteTake(tk.id)}
                              className="ml-auto p-1 rounded hover:bg-elevated text-on-surface-muted hover:text-error"
                              title="Xóa bản quay"
                            >
                              <Icon name="delete" className="text-[16px]" />
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </Panel>
        </div>

        {/* Right 5 cols: Multi-Clip Batch MP4 Import & Google Takeout ZIP Archive Import */}
        <aside className="col-span-12 xl:col-span-5 flex flex-col gap-gutter-lg xl:sticky xl:top-[72px]">
          {/* Card A: Multi-clip MP4 Import */}
          <Panel className="p-gutter-xl flex flex-col gap-3.5">
            <div className="flex items-center justify-between pb-2.5 border-b border-border">
              <div className="flex items-center gap-2">
                <Icon name="video_file" className="text-primary text-[20px]" />
                <h3 className="font-headline text-title-lg text-on-panel">
                  2. Nhập Video MP4 từ Google Flow
                </h3>
              </div>
              <Badge tone="success">Hỗ trợ nhiều clip</Badge>
            </div>

            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">
                Ánh xạ phân cảnh (Scene mapping)
              </span>
              <select
                value={importTargetScene}
                onChange={(e) => setImportTargetScene(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value="">Tự động khớp theo tên tệp (VD: SC-01_clip.mp4, scene_2.mp4)</option>
                {workspace.scenes.map((sc) => (
                  <option key={sc.scene_id} value={sc.scene_id}>
                    Gắn tất cả vào {sc.scene_code} — {sc.scene_title}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">
                Đánh dấu nguồn chi phí (Cost Management)
              </span>
              <select
                value={importBillingSource}
                onChange={(e) => setImportBillingSource(e.target.value as BillingSource)}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                <option value="SUBSCRIPTION_CREDITS">
                  Google AI Pro Subscription Credits (0 USD phí API)
                </option>
                <option value="EXTERNAL_PAID_CREDITS">External Paid Credits (nền tảng ngoài)</option>
              </select>
            </label>

            <div className="grid grid-cols-2 gap-2.5">
              <label className="flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">
                  Model đã dùng trên Flow
                </span>
                <input
                  type="text"
                  value={importModelLabel}
                  onChange={(e) => setImportModelLabel(e.target.value)}
                  className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">
                  Ghi chú prompt (tùy chọn)
                </span>
                <input
                  type="text"
                  value={importPromptNote}
                  onChange={(e) => setImportPromptNote(e.target.value)}
                  placeholder="Để trống = lấy prompt cảnh"
                  className="h-9 px-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                />
              </label>
            </div>

            <button
              type="button"
              disabled={busy !== null}
              onClick={() => batchFileInputRef.current?.click()}
              className="w-full h-10 inline-flex items-center justify-center gap-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
            >
              <Icon name="upload_file" className="text-[19px]" />
              <span>
                {busy === 'batch_import'
                  ? 'Đang nhập & phân tích FFprobe...'
                  : 'Chọn 1 hoặc nhiều tệp MP4 từ máy'}
              </span>
            </button>

            {batchResult && (
              <div className="p-3 rounded bg-background border border-border flex flex-col gap-1.5 text-body-sm">
                <span className="font-label text-label-sm text-success">
                  Kết quả nhập: {batchResult.imported_count} thành công · {batchResult.failed_count}{' '}
                  lỗi (Bảo toàn {batchResult.preserved_approved_takes} clip đã duyệt)
                </span>
                {batchResult.results.map((r, idx) => (
                  <div key={idx} className="flex items-center justify-between gap-2 text-[12px]">
                    <span className="font-mono text-on-surface truncate">{r.filename}</span>
                    <span className={r.ok ? 'text-secondary shrink-0' : 'text-error shrink-0'}>
                      {r.ok ? `${r.scene_code} · ${r.mapping_reason}` : r.error}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {/* Card B: Google Takeout / Flow ZIP Archive Importer */}
          <Panel className="p-gutter-xl flex flex-col gap-3.5 border-secondary/35">
            <div className="flex items-center justify-between pb-2.5 border-b border-border">
              <div className="flex items-center gap-2">
                <Icon name="unarchive" className="text-secondary text-[20px]" />
                <h3 className="font-headline text-title-lg text-on-panel">
                  Nhập Google Takeout / Flow Archive (.ZIP)
                </h3>
              </div>
              <Badge tone="secondary">Adaptive Parser</Badge>
            </div>

            <p className="font-body text-body-sm text-on-surface-muted">
              Tự động quét linh hoạt các tệp video, ảnh và metadata JSON/TXT trong gói xuất Google Takeout hoặc thư mục nén Google Flow (không giả định cấu trúc cố định), khớp với phân cảnh/nhân vật và báo cáo rõ mọi tệp không nhận diện được.
            </p>

            <button
              type="button"
              disabled={busy !== null}
              onClick={() => takeoutInputRef.current?.click()}
              className="w-full h-9 inline-flex items-center justify-center gap-2 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md hover:opacity-90 disabled:opacity-40"
            >
              <Icon name="folder_zip" className="text-[18px]" />
              <span>
                {busy === 'takeout_import'
                  ? 'Đang giải nén & đọc metadata...'
                  : 'Tải lên gói ZIP Google Takeout / Flow'}
              </span>
            </button>

            {takeoutResult && (
              <div className="p-3 rounded bg-background border border-border flex flex-col gap-2 text-body-sm">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="success">{takeoutResult.imported_videos.length} video</Badge>
                  <Badge tone="secondary">{takeoutResult.imported_images.length} ảnh</Badge>
                  <Badge tone="neutral">{takeoutResult.metadata_files_parsed} metadata</Badge>
                  {takeoutResult.unrecognized_entries.length > 0 && (
                    <Badge tone="warning">
                      {takeoutResult.unrecognized_entries.length} không nhận diện
                    </Badge>
                  )}
                </div>

                {takeoutResult.warnings.map((w, i) => (
                  <p key={i} className="text-[12px] text-[#F6C86E]">
                    • {w}
                  </p>
                ))}

                {takeoutResult.imported_videos.map((v, i) => (
                  <div key={i} className="text-[12px] text-on-surface">
                    <span className="font-mono text-secondary">{v.scene_code}</span>: {v.archive_path}{' '}
                    {v.extracted_model ? `(${v.extracted_model})` : ''}
                  </div>
                ))}

                {takeoutResult.unrecognized_entries.length > 0 && (
                  <div className="pt-1.5 border-t border-border flex flex-col gap-1">
                    <span className="font-label text-[11px] uppercase text-warning">
                      Tài nguyên không nhận diện được:
                    </span>
                    {takeoutResult.unrecognized_entries.map((u, i) => (
                      <div key={i} className="font-mono text-[11px] text-on-surface-muted break-all">
                        {u.archive_path} — {u.reason}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </Panel>
        </aside>
      </div>
    </div>
  );
}
