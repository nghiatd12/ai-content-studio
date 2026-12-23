import { useEffect, useRef, useState, type DragEvent, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import type { ReferenceVideoDetail, ReferenceVideoListItem } from '../types/api';
import { formatDateTimeVN, formatMs, INGEST_STATUS_LABELS } from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

const MODULE_OPTIONS: Array<{ key: string; label: string; description?: string; wide?: boolean }> = [
  { key: 'content', label: 'Phân tích nội dung' },
  { key: 'editing', label: 'Phân tích cách dựng' },
  { key: 'visual', label: 'Phân tích hình ảnh' },
  { key: 'audio', label: 'Phân tích âm thanh' },
  { key: 'storytelling', label: 'Phân tích storytelling' },
  { key: 'camera', label: 'Phân tích chuyển động camera' },
  {
    key: 'overall_style',
    label: 'Phân tích phong cách tổng thể',
    description: 'Tổng hợp DNA thị giác, nhịp dựng và mẫu prompt kỹ thuật có thể tái sử dụng.',
    wide: true,
  },
];

const DEFAULT_MODULES: Record<string, boolean> = {
  content: true,
  editing: true,
  visual: true,
  audio: true,
  storytelling: true,
  camera: true,
  overall_style: true,
};

const PIPELINE_STAGES = [
  { key: 'MEDIA_VALIDATION', label: 'Kiểm tra media & FFprobe', minProgress: 12 },
  { key: 'EXTRACTING', label: 'Tách âm thanh (FFmpeg)', minProgress: 25 },
  { key: 'KEYFRAME_EXTRACTION', label: 'Trích xuất Keyframes', minProgress: 45 },
  { key: 'ANALYZING', label: 'Phân tích Gemini AI', minProgress: 65 },
  { key: 'REPORT_REVIEW', label: 'Tổng hợp báo cáo', minProgress: 100 },
];

export function VideoReferenceLabPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const attachInputRef = useRef<HTMLInputElement | null>(null);

  const [inputTab, setInputTab] = useState<'upload' | 'url'>('upload');
  const [references, setReferences] = useState<ReferenceVideoListItem[]>([]);
  const [selectedRef, setSelectedRef] = useState<ReferenceVideoDetail | null>(null);
  const [modules, setModules] = useState<Record<string, boolean>>(DEFAULT_MODULES);

  // Upload form
  const [uploadTitle, setUploadTitle] = useState('');
  const [rightsNote, setRightsNote] = useState('');
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);

  // URL form
  const [urlInput, setUrlInput] = useState('');
  const [urlTitle, setUrlTitle] = useState('');
  const [ingestingUrl, setIngestingUrl] = useState(false);

  // Transcript fallback drawer
  const [showTranscriptBox, setShowTranscriptBox] = useState(false);
  const [transcriptText, setTranscriptText] = useState('');
  const [savingTranscript, setSavingTranscript] = useState(false);

  // Analysis job controls
  const [startingAnalysis, setStartingAnalysis] = useState(false);
  const [loadingList, setLoadingList] = useState(true);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const loadList = async (selectId?: string) => {
    setLoadingList(true);
    try {
      const list = await api.listReferences();
      setReferences(list);
      const targetId = selectId ?? searchParams.get('refId');
      if (targetId && list.some((r) => r.id === targetId)) {
        await loadDetail(targetId);
      } else if (list.length > 0 && !selectedRef) {
        await loadDetail(list[0].id);
      } else if (list.length === 0) {
        setSelectedRef(null);
      }
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể tải danh sách video tham khảo.',
      });
    } finally {
      setLoadingList(false);
    }
  };

  const loadDetail = async (id: string, silent = false) => {
    try {
      const detail = await api.getReference(id);
      setSelectedRef(detail);
      setSearchParams({ refId: detail.id });
      if (detail.analysis_modules_json && Object.keys(detail.analysis_modules_json).length > 0) {
        setModules({ ...DEFAULT_MODULES, ...detail.analysis_modules_json });
      }
      if (!silent && detail.transcript?.full_text) {
        setTranscriptText(detail.transcript.full_text);
      }
    } catch (err) {
      if (!silent) {
        setErrorBanner({
          message: err instanceof Error ? err.message : 'Không thể tải chi tiết video tham khảo.',
        });
      }
    }
  };

  useEffect(() => {
    void loadList();
  }, []);

  // Poll while background analysis is running
  const activeJobRunning = Boolean(
    selectedRef?.latest_job &&
      ['PENDING', 'QUEUED', 'RUNNING', 'WAITING_PROVIDER'].includes(selectedRef.latest_job.status),
  );

  useEffect(() => {
    if (!selectedRef || !activeJobRunning) return;
    const timer = window.setInterval(() => {
      void loadDetail(selectedRef.id, true);
      void api.listReferences().then(setReferences).catch(() => {});
    }, 2000);
    return () => window.clearInterval(timer);
  }, [selectedRef?.id, activeJobRunning]);

  const handleUploadFile = async (file: File, attachToId?: string) => {
    setUploading(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const created = await api.uploadReferenceVideo({
        file,
        title: attachToId ? undefined : uploadTitle.trim() || undefined,
        rights_note: rightsNote.trim() || undefined,
        reference_id: attachToId,
      });
      setUploadTitle('');
      setRightsNote('');
      setSuccessMsg(
        attachToId
          ? `Đã đính kèm tệp video "${file.name}" vào mục tham khảo.`
          : `Đã tải lên "${created.title}" và kiểm tra FFprobe thành công.`,
      );
      await loadList(created.id);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorBanner({ message: err.message, detail: err.detail });
      } else {
        setErrorBanner({ message: err instanceof Error ? err.message : 'Tải lên video thất bại.' });
      }
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      void handleUploadFile(file);
    }
  };

  const handleIngestUrl = async (e: FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setIngestingUrl(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const created = await api.ingestReferenceUrl({
        url: urlInput.trim(),
        title: urlTitle.trim() || undefined,
        rights_note: rightsNote.trim() || undefined,
      });
      setUrlInput('');
      setUrlTitle('');
      setSuccessMsg(
        'Đã lưu metadata/oEmbed từ URL. Để phân tích đầy đủ khung hình & âm thanh, hãy tải lên tệp video bạn có quyền sử dụng hoặc nhập transcript.',
      );
      await loadList(created.id);
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể nạp URL video tham khảo.',
      });
    } finally {
      setIngestingUrl(false);
    }
  };

  const handleSaveTranscript = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedRef || !transcriptText.trim()) return;
    setSavingTranscript(true);
    setErrorBanner(null);
    try {
      const updated = await api.saveReferenceTranscript(selectedRef.id, {
        language: 'vi',
        text: transcriptText.trim(),
      });
      setSelectedRef(updated);
      setShowTranscriptBox(false);
      setSuccessMsg('Đã lưu transcript (hỗ trợ SRT/VTT hoặc văn bản thuần). Bạn có thể chạy phân tích ngay.');
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể lưu transcript.',
      });
    } finally {
      setSavingTranscript(false);
    }
  };

  const handleStartAnalysis = async () => {
    if (!selectedRef) return;
    setStartingAnalysis(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const res = await api.analyzeReference(selectedRef.id, {
        modules,
        run_async: true,
      });
      setSelectedRef(res.reference);
      setSuccessMsg('Đã đưa video vào hàng đợi phân tích nền (FFmpeg + Gemini đa phương thức).');
      await api.listReferences().then(setReferences);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorBanner({ message: err.message, detail: err.detail });
      } else {
        setErrorBanner({ message: err instanceof Error ? err.message : 'Không thể bắt đầu phân tích.' });
      }
    } finally {
      setStartingAnalysis(false);
    }
  };

  const handleCancelJob = async () => {
    if (!selectedRef?.latest_job) return;
    await api.cancelJob(selectedRef.latest_job.id);
    await loadDetail(selectedRef.id);
    await api.listReferences().then(setReferences);
  };

  const handleRetryJob = async () => {
    if (!selectedRef?.latest_job) return;
    setErrorBanner(null);
    try {
      await api.retryJob(selectedRef.latest_job.id);
      await loadDetail(selectedRef.id);
    } catch (err) {
      setErrorBanner({ message: err instanceof Error ? err.message : 'Không thể thử lại tác vụ.' });
    }
  };

  const handleDeleteRef = async (id: string) => {
    if (!window.confirm('Xóa video tham khảo này cùng toàn bộ keyframe và báo cáo phân tích?')) return;
    await api.deleteReference(id);
    if (selectedRef?.id === id) setSelectedRef(null);
    await loadList();
  };

  const enabledCount = Object.values(modules).filter(Boolean).length;
  const progressPct = selectedRef?.latest_job?.progress ?? (selectedRef?.latest_analysis ? 100 : 0);

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left 8 cols: Upload/URL Ingest + Preview + Modules */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">
              Phòng lab phân tích video tham khảo
            </h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Tải lên tệp video cục bộ (luồng phân tích đầy đủ ưu tiên) hoặc dán URL TikTok/YouTube để lấy metadata/embed hợp lệ.
            </p>
          </div>
          {selectedRef?.latest_analysis && (
            <Link
              to={`/video-analysis-report?refId=${selectedRef.id}`}
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 hover:opacity-90 font-label text-label-lg shrink-0"
            >
              <Icon name="bookmarks" className="text-[18px]" />
              <span>Mở báo cáo phân tích</span>
            </Link>
          )}
        </section>

        {errorBanner && <ErrorBanner message={errorBanner.message} detail={errorBanner.detail} />}
        {successMsg && (
          <div className="p-3.5 rounded-md bg-success-container/70 border border-success/40 flex items-center gap-2 text-on-success-container font-body text-body-md">
            <Icon name="check_circle" className="text-success text-[18px] shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Import Video Card matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-headline text-title-lg text-on-surface">Nhập video tham khảo</h2>
            <div role="tablist" className="flex items-center gap-1 bg-sidebar p-1 rounded border border-border">
              <button
                type="button"
                role="tab"
                aria-selected={inputTab === 'upload'}
                onClick={() => setInputTab('upload')}
                className={`px-3 py-1.5 rounded font-label text-label-md transition-colors ${
                  inputTab === 'upload'
                    ? 'bg-elevated text-on-elevated border border-primary/50'
                    : 'text-on-surface-muted hover:text-on-surface'
                }`}
              >
                Tải video từ máy tính (Ưu tiên)
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={inputTab === 'url'}
                onClick={() => setInputTab('url')}
                className={`px-3 py-1.5 rounded font-label text-label-md transition-colors ${
                  inputTab === 'url'
                    ? 'bg-elevated text-on-elevated border border-primary/50'
                    : 'text-on-surface-muted hover:text-on-surface'
                }`}
              >
                Dán liên kết TikTok / YouTube
              </button>
            </div>
          </div>

          {inputTab === 'upload' ? (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <input
                  type="text"
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="Tiêu đề gợi nhớ (để trống sẽ lấy theo tên tệp)..."
                  className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface focus:outline-none focus:border-primary"
                />
                <input
                  type="text"
                  value={rightsNote}
                  onChange={(e) => setRightsNote(e.target.value)}
                  placeholder="Ghi chú quyền sử dụng (tùy chọn)..."
                  className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface focus:outline-none focus:border-primary"
                />
              </div>

              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
                className={`rounded-md border border-dashed p-5 flex flex-col sm:flex-row items-center justify-between gap-4 transition-colors ${
                  dragging
                    ? 'border-primary bg-primary-container/20'
                    : 'border-border bg-sidebar hover:border-secondary/60'
                }`}
              >
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded bg-elevated border border-border flex items-center justify-center shrink-0">
                    <Icon
                      name={uploading ? 'progress_activity' : 'upload_file'}
                      className={`text-secondary text-[20px] ${uploading ? 'animate-spin' : ''}`}
                    />
                  </div>
                  <div className="flex flex-col">
                    <span className="font-label text-label-md text-on-surface">
                      {uploading
                        ? 'Đang tải lên và kiểm tra FFprobe...'
                        : 'Kéo thả tệp video từ máy tính vào đây'}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-muted">
                      Hỗ trợ MP4, MOV, WebM, MKV · Phân tích đầy đủ hình ảnh, keyframe, âm thanh &amp; timeline
                    </span>
                  </div>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".mp4,.mov,.webm,.mkv,video/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void handleUploadFile(f);
                    e.target.value = '';
                  }}
                />
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => fileInputRef.current?.click()}
                  className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90 disabled:opacity-50 shrink-0"
                >
                  {uploading ? 'Đang tải...' : 'Chọn tệp video'}
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleIngestUrl} className="flex flex-col gap-3">
              <div className="flex flex-col sm:flex-row gap-3">
                <div className="relative flex-1">
                  <Icon
                    name="link"
                    className="text-on-surface-muted text-[18px] absolute left-3 top-1/2 -translate-y-1/2"
                  />
                  <input
                    type="url"
                    required
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    placeholder="Dán URL video YouTube hoặc TikTok tại đây..."
                    className="w-full h-10 pl-10 pr-3 rounded bg-sidebar border border-border font-mono text-mono-xs text-on-surface focus:outline-none focus:border-primary"
                  />
                </div>
                <button
                  type="submit"
                  disabled={ingestingUrl}
                  className="inline-flex items-center justify-center gap-2 px-4 h-10 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md shrink-0"
                >
                  <Icon name="cloud_download" className="text-[18px]" />
                  <span>{ingestingUrl ? 'Đang nạp...' : 'Nạp metadata'}</span>
                </button>
              </div>
              <p className="font-body text-body-sm text-on-surface-muted">
                Lưu ý: Ứng dụng chỉ dùng oEmbed/metadata chính thức của YouTube/TikTok, không scraping hay tải MP4 trái phép. Sau khi nạp URL, hãy tải lên tệp video bạn sở hữu hoặc nhập transcript để phân tích.
              </p>
            </form>
          )}

          {/* Selected Reference Video Preview & Real FFprobe Metadata */}
          {selectedRef && (
            <div className="p-4 rounded-md bg-sidebar border border-border grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
              <div className="md:col-span-5 relative rounded overflow-hidden border border-border aspect-video bg-background flex items-center justify-center">
                {selectedRef.media_url ? (
                  <video
                    key={selectedRef.media_url}
                    src={selectedRef.media_url}
                    poster={selectedRef.thumbnail_url ?? undefined}
                    controls
                    className="w-full h-full object-contain bg-black"
                  />
                ) : selectedRef.thumbnail_url ? (
                  <img
                    src={selectedRef.thumbnail_url}
                    alt={selectedRef.title}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <div className="flex flex-col items-center gap-2 text-on-surface-muted p-4 text-center">
                    <Icon name="movie" className="text-[28px]" />
                    <span className="font-body text-body-sm">Chưa có tệp media cục bộ</span>
                  </div>
                )}
              </div>

              <div className="md:col-span-7 flex flex-col gap-3 min-w-0">
                <div className="flex flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="secondary">{selectedRef.platform}</Badge>
                    <Badge tone={(INGEST_STATUS_LABELS[selectedRef.ingest_status] ?? { tone: 'neutral' }).tone}>
                      {(INGEST_STATUS_LABELS[selectedRef.ingest_status] ?? { label: selectedRef.ingest_status }).label}
                    </Badge>
                    {selectedRef.creator_name && (
                      <span className="font-mono text-mono-xs text-on-surface-muted truncate">
                        {selectedRef.creator_name}
                      </span>
                    )}
                  </div>
                  <h3 className="font-headline text-title-lg text-on-surface break-words">
                    {selectedRef.title}
                  </h3>
                </div>

                <div className="grid grid-cols-3 gap-2 p-3 rounded bg-panel border border-border">
                  <div className="flex flex-col">
                    <span className="font-label text-label-sm text-on-surface-muted">Thời lượng</span>
                    <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                      {selectedRef.duration_ms ? formatMs(selectedRef.duration_ms) : 'Chưa rõ'}
                    </span>
                  </div>
                  <div className="flex flex-col">
                    <span className="font-label text-label-sm text-on-surface-muted">Độ phân giải</span>
                    <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                      {selectedRef.width && selectedRef.height
                        ? `${selectedRef.width}×${selectedRef.height}`
                        : 'Chưa rõ'}
                    </span>
                  </div>
                  <div className="flex flex-col">
                    <span className="font-label text-label-sm text-on-surface-muted">Codec / FPS</span>
                    <span className="font-mono text-mono-sm text-on-surface truncate">
                      {selectedRef.video_codec
                        ? `${selectedRef.video_codec}${selectedRef.fps ? ` · ${selectedRef.fps}fps` : ''}`
                        : '—'}
                    </span>
                  </div>
                </div>

                {/* Attach Media or Transcript Fallback when URL-only */}
                {!selectedRef.has_local_media && (
                  <div className="p-3 rounded bg-[#231D12] border border-warning/40 flex flex-wrap items-center justify-between gap-2">
                    <span className="font-body text-body-sm text-[#F6C86E]">
                      Mục này chưa có tệp video cục bộ. Tải lên tệp video hoặc dán transcript/SRT để phân tích.
                    </span>
                    <div className="flex items-center gap-2">
                      <input
                        ref={attachInputRef}
                        type="file"
                        accept=".mp4,.mov,.webm,.mkv,video/*"
                        className="hidden"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) void handleUploadFile(f, selectedRef.id);
                          e.target.value = '';
                        }}
                      />
                      <button
                        type="button"
                        onClick={() => attachInputRef.current?.click()}
                        className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                      >
                        Đính kèm MP4/MOV
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowTranscriptBox((v) => !v)}
                        className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
                      >
                        Nhập Transcript/SRT
                      </button>
                    </div>
                  </div>
                )}

                {showTranscriptBox && (
                  <form onSubmit={handleSaveTranscript} className="flex flex-col gap-2">
                    <textarea
                      rows={4}
                      value={transcriptText}
                      onChange={(e) => setTranscriptText(e.target.value)}
                      placeholder="Dán nội dung phụ đề SRT/VTT hoặc lời thoại văn bản thuần..."
                      className="p-2.5 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
                    />
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setShowTranscriptBox(false)}
                        className="px-3 py-1 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
                      >
                        Đóng
                      </button>
                      <button
                        type="submit"
                        disabled={savingTranscript}
                        className="px-3 py-1 rounded bg-secondary text-on-secondary font-label text-label-sm"
                      >
                        {savingTranscript ? 'Đang lưu...' : 'Lưu transcript'}
                      </button>
                    </div>
                  </form>
                )}

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    {selectedRef.keyframes.length} keyframe · {selectedRef.has_audio ? 'Có âm thanh' : 'Không có audio'}
                  </span>
                  <div className="flex items-center gap-2">
                    {selectedRef.has_local_media && (
                      <button
                        type="button"
                        onClick={() => setShowTranscriptBox((v) => !v)}
                        className="px-3 py-2 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
                      >
                        Transcript thủ công
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={
                        startingAnalysis ||
                        activeJobRunning ||
                        (!selectedRef.has_local_media && !selectedRef.transcript)
                      }
                      onClick={handleStartAnalysis}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 disabled:opacity-40 font-label text-label-lg"
                    >
                      <Icon
                        name={activeJobRunning || startingAnalysis ? 'progress_activity' : 'psychology'}
                        className={`text-[18px] ${activeJobRunning || startingAnalysis ? 'animate-spin' : ''}`}
                      />
                      <span>
                        {activeJobRunning
                          ? `Đang phân tích (${progressPct}%)`
                          : selectedRef.latest_analysis
                            ? 'Phân tích lại'
                            : 'Phân tích video'}
                      </span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </Panel>

        {/* Analysis Module Checkboxes matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-col gap-0.5">
              <h2 className="font-headline text-title-lg text-on-surface">
                Cấu hình trích xuất kiến thức
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">
                Chọn các khía cạnh nghệ thuật và kỹ thuật mà Gemini đa phương thức sẽ bóc tách từ video.
              </p>
            </div>
            <Badge tone="primary">{enabledCount}/7 mô-đun đang bật</Badge>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {MODULE_OPTIONS.map((opt) => (
              <label
                key={opt.key}
                className={`flex items-center justify-between gap-3 p-3 rounded border cursor-pointer transition-colors ${
                  opt.wide
                    ? 'sm:col-span-2 lg:col-span-3 bg-elevated border-border'
                    : 'bg-sidebar border-border hover:bg-elevated/60'
                }`}
              >
                <div className="flex flex-col">
                  <span className="font-label text-label-md text-on-surface">{opt.label}</span>
                  {opt.description && (
                    <span className="font-body text-body-sm text-on-surface-muted">
                      {opt.description}
                    </span>
                  )}
                </div>
                <input
                  type="checkbox"
                  checked={Boolean(modules[opt.key])}
                  onChange={(e) => setModules({ ...modules, [opt.key]: e.target.checked })}
                  className="h-4 w-4 rounded accent-[#8B7CFF]"
                />
              </label>
            ))}
          </div>
        </Panel>

        {/* Extracted Keyframes Strip when available */}
        {selectedRef && selectedRef.keyframes.length > 0 && (
          <Panel className="p-gutter-xl flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-title-lg text-on-surface">
                Khung hình đại diện đã trích xuất (FFmpeg Scene Sampling)
              </h2>
              <Badge tone="secondary" mono>
                {selectedRef.keyframes.length} keyframes
              </Badge>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {selectedRef.keyframes.map((kf) => (
                <div key={kf.id} className="rounded overflow-hidden border border-border bg-sidebar">
                  <div className="relative aspect-video bg-black">
                    <img
                      src={kf.image_url}
                      alt={`Keyframe tại ${formatMs(kf.timestamp_ms)}`}
                      className="w-full h-full object-cover"
                    />
                    <span className="absolute bottom-1.5 right-1.5 px-1.5 py-0.5 rounded bg-background/90 border border-border font-mono text-[11px] text-on-surface tabular-nums">
                      {formatMs(kf.timestamp_ms)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        )}
      </div>

      {/* Right 4 cols: Progress + Recent References Queue */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        {/* Live Analysis Progress Card matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Icon name="analytics" className="text-secondary text-[20px]" />
              <h2 className="font-headline text-title-lg text-on-surface">Tiến trình phân tích</h2>
            </div>
            <span className="font-mono text-mono-sm text-secondary tabular-nums">{progressPct}%</span>
          </div>

          <div className="w-full h-2 rounded-full bg-elevated overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                selectedRef?.ingest_status === 'FAILED'
                  ? 'bg-error'
                  : progressPct === 100
                    ? 'bg-success'
                    : 'bg-secondary'
              }`}
              style={{ width: `${progressPct}%` }}
            />
          </div>

          <div className="flex flex-col gap-2">
            {PIPELINE_STAGES.map((stage) => {
              const done =
                Boolean(selectedRef?.latest_analysis) ||
                (Boolean(selectedRef) &&
                  progressPct >= stage.minProgress &&
                  selectedRef?.ingest_status !== 'FAILED');
              const active =
                activeJobRunning &&
                selectedRef?.ingest_status === stage.key;
              return (
                <div
                  key={stage.key}
                  className={`flex items-center justify-between gap-2 p-3 rounded border ${
                    active
                      ? 'bg-elevated border-secondary/60'
                      : 'bg-sidebar border-border'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Icon
                      name={done ? 'check_circle' : active ? 'progress_activity' : 'schedule'}
                      className={`text-[18px] shrink-0 ${
                        done
                          ? 'text-success'
                          : active
                            ? 'text-secondary animate-spin'
                            : 'text-on-surface-muted'
                      }`}
                    />
                    <span
                      className={`font-label text-label-md truncate ${
                        done || active ? 'text-on-surface' : 'text-on-surface-muted'
                      }`}
                    >
                      {stage.label}
                    </span>
                  </div>
                  <span
                    className={`font-label text-label-sm shrink-0 ${
                      done ? 'text-success' : active ? 'text-secondary' : 'text-on-surface-muted'
                    }`}
                  >
                    {done ? 'Xong' : active ? 'Đang chạy' : 'Chờ'}
                  </span>
                </div>
              );
            })}
          </div>

          {selectedRef?.error_message && (
            <div className="p-3 rounded bg-[#291212] border border-error/40 text-[#FFB4AE] font-body text-body-sm">
              {selectedRef.error_message}
            </div>
          )}

          {selectedRef?.latest_job && (
            <div className="flex items-center gap-2 pt-1">
              {activeJobRunning && (
                <button
                  type="button"
                  onClick={handleCancelJob}
                  className="flex-1 px-3 py-1.5 rounded bg-elevated border border-border hover:border-error font-label text-label-md text-on-surface"
                >
                  Hủy phân tích
                </button>
              )}
              {['FAILED', 'CANCELLED'].includes(selectedRef.latest_job.status) && (
                <button
                  type="button"
                  onClick={handleRetryJob}
                  className="flex-1 px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Thử lại phân tích
                </button>
              )}
              {selectedRef.latest_analysis && (
                <button
                  type="button"
                  onClick={() => navigate(`/video-analysis-report?refId=${selectedRef.id}`)}
                  className="flex-1 px-3 py-1.5 rounded bg-success-container text-on-success-container border border-success/40 font-label text-label-md"
                >
                  Xem báo cáo chi tiết
                </button>
              )}
            </div>
          )}
        </Panel>

        {/* Reference Library Queue from SQLite */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-surface">Video tham khảo đã nạp</h2>
            <Badge tone="neutral" mono>
              {references.length} video
            </Badge>
          </div>

          {loadingList ? (
            <LoadingCard label="Đang tải danh sách video..." />
          ) : references.length === 0 ? (
            <EmptyState
              icon="science"
              title="Chưa có video tham khảo"
              description="Tải lên tệp video MP4/MOV/WebM ở khung bên trái để bắt đầu phân tích."
            />
          ) : (
            <div className="flex flex-col gap-2.5 max-h-[420px] overflow-y-auto">
              {references.map((item) => {
                const st = INGEST_STATUS_LABELS[item.ingest_status] ?? {
                  label: item.ingest_status,
                  tone: 'neutral' as const,
                };
                const isSelected = selectedRef?.id === item.id;
                return (
                  <div
                    key={item.id}
                    onClick={() => void loadDetail(item.id)}
                    className={`cursor-pointer p-3 rounded border transition-colors flex flex-col gap-2.5 ${
                      isSelected
                        ? 'bg-elevated border-primary'
                        : 'bg-sidebar border-border hover:border-secondary/60'
                    }`}
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      <div className="w-16 aspect-video rounded bg-background border border-border overflow-hidden shrink-0 flex items-center justify-center">
                        {item.thumbnail_url ? (
                          <img
                            src={item.thumbnail_url}
                            alt={item.title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <Icon name="movie" className="text-on-surface-muted text-[18px]" />
                        )}
                      </div>
                      <div className="flex flex-col gap-0.5 min-w-0 flex-1">
                        <span className="font-title text-title-md text-on-surface line-clamp-2 leading-snug">
                          {item.title}
                        </span>
                        <span className="font-mono text-[11px] text-on-surface-muted">
                          {item.platform} · {item.duration_ms ? formatMs(item.duration_ms) : 'URL'} · {item.insights_count} bài học
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between gap-2 pt-2 border-t border-border">
                      <div className="flex items-center gap-2 min-w-0">
                        <Badge tone={st.tone}>{st.label}</Badge>
                        <span className="font-mono text-[11px] text-on-surface-muted truncate">
                          {formatDateTimeVN(item.created_at)}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDeleteRef(item.id);
                        }}
                        title="Xóa video tham khảo"
                        className="text-on-surface-muted hover:text-error shrink-0"
                      >
                        <Icon name="delete" className="text-[16px]" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Panel>
      </aside>
    </div>
  );
}
