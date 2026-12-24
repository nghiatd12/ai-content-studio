import { useCallback, useEffect, useState } from 'react';
import { api, ApiClientError } from '../../api/client';
import type { VoiceStudioWorkspaceData, VoiceTrackItemData } from '../../types/api';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../ui/Primitives';

interface Props {
  projectId: string;
  projectTitle: string;
  onSuccess: (msg: string) => void;
}

export function VietnameseVoiceStudioPanel({ projectId, projectTitle, onSuccess }: Props) {
  const [ws, setWs] = useState<VoiceStudioWorkspaceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [providerKey, setProviderKey] = useState<'korvatts_local' | 'zerotts_local'>('korvatts_local');
  const [voiceId, setVoiceId] = useState('bao_kim');
  const [title, setTitle] = useState('Giọng thuyết minh tiếng Việt (KorvaTTS Local)');
  const [text, setText] = useState(
    'Chào mừng bạn đến với AI Content Studio. Giọng thuyết minh tiếng Việt này được tổng hợp hoàn toàn cục bộ trên CPU Windows với chi phí bằng không.',
  );
  const [speed, setSpeed] = useState(1.02);
  const [autoNormalize, setAutoNormalize] = useState(true);
  const [audacityInfo, setAudacityInfo] = useState<{ local_wav_path: string; instructions_vi: string } | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getVoiceStudioWorkspace(projectId);
      setWs(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải Studio Giọng Đọc Tiếng Việt.');
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const activeProvider = ws?.providers.find((p) => p.provider_key === providerKey);

  const handleSynthesize = async () => {
    if (!text.trim()) return;
    setBusy('synth');
    setError(null);
    try {
      const track = await api.synthesizeVietnameseVoiceLocal(projectId, {
        provider_key: providerKey,
        voice_id: voiceId,
        title: title.trim() || 'Thuyết minh tiếng Việt cục bộ',
        text: text.trim(),
        speed,
        intended_use: 'NARRATION',
        auto_normalize: autoNormalize,
      });
      onSuccess(
        `Đã tạo tệp WAV thực tế (${((track.duration_ms ?? 0) / 1000).toFixed(1)}s · ${track.qa_report?.sample_rate_hz ?? 44100} Hz · 0 USD API)!`,
      );
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Lỗi tổng hợp giọng đọc cục bộ.');
    } finally {
      setBusy(null);
    }
  };

  const handleProcessTrack = async (track: VoiceTrackItemData, noiseReduction: boolean) => {
    setBusy(`proc-${track.id}`);
    setError(null);
    try {
      const out = await api.processVoiceTrack(track.id, {
        trim_start_ms: 0,
        normalize_lufs: true,
        target_lufs: -16.0,
        noise_reduction: noiseReduction,
      });
      onSuccess(`Đã chuẩn hóa âm lượng (-16 LUFS${noiseReduction ? ' + lọc nhiễu' : ''}): "${out.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể xử lý âm thanh bằng FFmpeg.');
    } finally {
      setBusy(null);
    }
  };

  const handleApprovePronunciation = async (track: VoiceTrackItemData, status: 'APPROVED' | 'NEEDS_EDIT') => {
    setBusy(`qa-${track.id}`);
    try {
      await api.reviewVoiceTrackQA(track.id, status);
      onSuccess(status === 'APPROVED' ? `Đã duyệt phát âm "${track.title}".` : `Đã đánh dấu cần sửa lời thoại "${track.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật trạng thái phát âm.');
    } finally {
      setBusy(null);
    }
  };

  const handleAudacityHandoff = async (trackId: string) => {
    try {
      const info = await api.getAudacityHandoff(trackId);
      setAudacityInfo(info);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không lấy được đường dẫn Audacity handoff.');
    }
  };

  if (loading) return <LoadingCard label="Đang kiểm tra sidecar TTS tiếng Việt & RAM hệ thống..." />;

  const mem = ws?.sidecar_health?.memory;

  return (
    <div className="flex flex-col gap-5">
      {error && <ErrorBanner message={error} onRetry={loadWorkspace} />}

      {/* Sidecar Health + Hardware Safety Bar */}
      <Panel className="p-4 border-primary/40 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="success">FREE_LOCAL · 0 USD API</Badge>
            <Badge tone="primary">Isolated Sidecar · Lazy Load</Badge>
            <Badge tone="secondary">Chỉ Thuyết Minh (Không Giả Giọng Hát)</Badge>
            {ws?.sidecar_health?.low_ram_warning && <Badge tone="warning">Cảnh báo RAM thấp</Badge>}
          </div>
          <h2 className="font-headline text-title-lg text-on-surface mt-2">
            Studio Giọng Đọc Tiếng Việt Cục Bộ (CPU ONNX) — {projectTitle}
          </h2>
          <p className="font-body text-body-sm text-on-surface-muted mt-1">
            Chạy tách biệt hoàn toàn khỏi tiến trình FastAPI chính, tuần tự 1 tác vụ/lần và giải phóng sạch RAM ngay sau khi xuất WAV.
          </p>
        </div>

        {mem && (
          <div className="p-3 rounded bg-elevated border border-border font-mono text-[12px] text-on-surface">
            <div>RAM trống: <span className="text-success font-bold">{Math.round(mem.avail_ram_mb)} MB</span> / {Math.round(mem.total_ram_mb)} MB</div>
            <div className="text-on-surface-muted">Đang sử dụng: {mem.used_pct}% · Không nạp 2 model cùng lúc</div>
          </div>
        )}
      </Panel>

      {/* Synthesis Form */}
      <Panel className="p-4 flex flex-col gap-3">
        <h3 className="font-headline text-title-md text-on-surface">
          1. Tổng hợp giọng thuyết minh tiếng Việt thực tế (WAV cục bộ)
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
            Engine TTS cục bộ (Đã benchmark 10 câu)
            <select
              value={providerKey}
              onChange={(e) => {
                const next = e.target.value as 'korvatts_local' | 'zerotts_local';
                setProviderKey(next);
                const firstVoice = ws?.providers.find((p) => p.provider_key === next)?.voices[0]?.id ?? 'bao_kim';
                setVoiceId(firstVoice);
              }}
              className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
            >
              {(ws?.providers ?? [])
                .filter((p) => p.provider_key === 'korvatts_local' || p.provider_key === 'zerotts_local')
                .map((p) => (
                  <option key={p.provider_key} value={p.provider_key}>
                    [{p.tier}] {p.display_name} (~{p.estimated_peak_ram_mb} MB RAM)
                  </option>
                ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
            Chọn giọng đọc ({activeProvider?.voices.length ?? 0} giọng có sẵn)
            <select
              value={voiceId}
              onChange={(e) => setVoiceId(e.target.value)}
              className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
            >
              {(activeProvider?.voices ?? []).map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
            Tốc độ đọc ({speed.toFixed(2)}×) &amp; Chuẩn hóa
            <div className="flex items-center gap-3 h-9">
              <input
                type="range"
                min={0.8}
                max={1.25}
                step={0.02}
                value={speed}
                onChange={(e) => setSpeed(Number(e.target.value))}
                className="flex-1"
              />
              <label className="flex items-center gap-1.5 text-[12px] text-on-surface">
                <input
                  type="checkbox"
                  checked={autoNormalize}
                  onChange={(e) => setAutoNormalize(e.target.checked)}
                />
                <span>-16 LUFS</span>
              </label>
            </div>
          </label>
        </div>

        {activeProvider && (
          <p className="text-[12px] text-on-surface-muted bg-elevated px-3 py-2 rounded border border-border">
            {activeProvider.notes_vi}
          </p>
        )}

        <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
          Tiêu đề bản thu
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
          />
        </label>

        <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
          Lời thoại thuyết minh tiếng Việt (Hỗ trợ xen kẽ thuật ngữ tiếng Anh)
          <textarea
            rows={4}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="p-3 rounded bg-elevated border border-border text-on-surface text-body-sm"
          />
        </label>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleSynthesize}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90"
          >
            <Icon name="record_voice_over" className="text-[18px]" />
            <span>{busy === 'synth' ? 'Đang chạy sidecar ONNX CPU...' : 'Tạo giọng đọc WAV cục bộ (0 USD)'}</span>
          </button>
          <a
            href={ws?.audacity_workflow.official_url ?? 'https://www.audacityteam.org/'}
            target="_blank"
            rel="noreferrer"
            className="px-3 py-2 rounded bg-elevated border border-border text-label-sm text-on-surface hover:border-primary"
          >
            Mở Audacity (Biên tập ngoài miễn phí) ↗
          </a>
        </div>
      </Panel>

      {audacityInfo && (
        <Panel className="p-3 border-info/50 bg-elevated flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <span className="font-label text-label-md text-info">Bàn giao tệp WAV sang Audacity</span>
            <button type="button" onClick={() => setAudacityInfo(null)} className="text-label-sm text-on-surface-muted">
              Đóng
            </button>
          </div>
          <code className="text-[12px] font-mono text-on-surface bg-surface p-2 rounded">{audacityInfo.local_wav_path}</code>
          <p className="text-[12px] text-on-surface-muted">{audacityInfo.instructions_vi}</p>
        </Panel>
      )}

      {/* Track List + Waveform + 7-Point Audio QA */}
      <Panel className="p-4 flex flex-col gap-3">
        <h3 className="font-headline text-title-md text-on-surface">
          2. Danh sách bản thu &amp; Kiểm định Audio QA 7 tiêu chí ({ws?.tracks.length ?? 0} track)
        </h3>

        {(ws?.tracks.length ?? 0) === 0 ? (
          <p className="text-body-sm text-on-surface-muted">Chưa có bản thu nào trong dự án này.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {(ws?.tracks ?? []).map((tr) => (
              <div key={tr.id} className="p-3.5 rounded-lg border border-border bg-elevated flex flex-col gap-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-label text-label-md text-on-surface">{tr.title}</div>
                    <div className="font-mono text-[11px] text-on-surface-muted">
                      {tr.provider} · voice={tr.voice_id ?? 'n/a'} · {((tr.duration_ms ?? 0) / 1000).toFixed(2)}s
                      {tr.qa_report ? ` · ${tr.qa_report.sample_rate_hz} Hz · RMS ${tr.qa_report.rms_dbfs} dBFS · Peak ${tr.qa_report.peak_dbfs} dBFS` : ''}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge tone={tr.approval_status === 'APPROVED' ? 'success' : 'neutral'}>{tr.approval_status}</Badge>
                    {tr.qa_report && (
                      <Badge tone={tr.qa_report.overall_status === 'PASS' ? 'success' : tr.qa_report.overall_status === 'WARN' ? 'warning' : 'error'}>
                        Audio QA: {tr.qa_report.overall_status}
                      </Badge>
                    )}
                  </div>
                </div>

                {/* Mini waveform */}
                {tr.waveform.length > 0 && (
                  <div className="h-10 flex items-end gap-[2px] px-2 py-1 rounded bg-surface border border-border">
                    {tr.waveform.map((v, i) => (
                      <div
                        key={i}
                        className="flex-1 bg-primary/80 rounded-t"
                        style={{ height: `${Math.max(8, Math.round(v * 100))}%` }}
                      />
                    ))}
                  </div>
                )}

                {tr.audio_url && <audio controls src={tr.audio_url} className="w-full h-9" />}

                {tr.qa_report?.checks && (
                  <div className="flex flex-wrap gap-1.5">
                    {tr.qa_report.checks.map((c) => (
                      <span
                        key={c.check_key}
                        title={c.detail_vi}
                        className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                          c.status === 'PASS'
                            ? 'bg-success/15 text-success'
                            : c.status === 'WARN'
                              ? 'bg-warning/15 text-warning'
                              : 'bg-danger/15 text-danger'
                        }`}
                      >
                        {c.check_key}: {c.measured_value} ({c.status})
                      </span>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap gap-2 pt-1 border-t border-border">
                  <button
                    type="button"
                    onClick={() => handleApprovePronunciation(tr, 'APPROVED')}
                    disabled={busy !== null}
                    className="px-3 py-1 rounded bg-success/20 text-success text-label-sm"
                  >
                    Duyệt phát âm ✓
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProcessTrack(tr, false)}
                    disabled={busy !== null}
                    className="px-3 py-1 rounded bg-primary/20 text-primary text-label-sm"
                  >
                    Chuẩn hóa -16 LUFS
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProcessTrack(tr, true)}
                    disabled={busy !== null}
                    className="px-3 py-1 rounded bg-info/20 text-info text-label-sm"
                  >
                    Lọc nhiễu + Chuẩn hóa
                  </button>
                  <button
                    type="button"
                    onClick={() => handleAudacityHandoff(tr.id)}
                    className="px-3 py-1 rounded bg-panel border border-border text-on-surface text-label-sm"
                  >
                    Mở trong Audacity
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
