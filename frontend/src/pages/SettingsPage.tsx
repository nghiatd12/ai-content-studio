import { useEffect, useState } from 'react';
import { api, ApiClientError } from '../api/client';
import type {
  AppSettingsPayload,
  AppSettingsResponse,
  BackupInfoItem,
  DiagnosticsData,
} from '../types/api';
import { formatBytes, formatDateTimeVN } from '../utils/format';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

export function SettingsPage() {
  const [data, setData] = useState<AppSettingsResponse | null>(null);
  const [form, setForm] = useState<AppSettingsPayload | null>(null);
  const [backups, setBackups] = useState<BackupInfoItem[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsData | null>(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null);
  const [confirmRestore, setConfirmRestore] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, bks, diag] = await Promise.all([
        api.getSettings(),
        api.listBackups(),
        api.getDiagnostics(),
      ]);
      setData(res);
      setForm(res.settings);
      setBackups(bks);
      setDiagnostics(diag);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải cài đặt hệ thống.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const handleSave = async () => {
    if (!form) return;
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      const res = await api.updateSettings(form);
      setData(res);
      setForm(res.settings);
      setSavedMsg('Đã lưu cài đặt cục bộ vào SQLite.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu cài đặt.');
    } finally {
      setSaving(false);
    }
  };

  const handleCreateBackup = async () => {
    setBusyAction('backup');
    setError(null);
    setSavedMsg(null);
    try {
      const created = await api.createBackup();
      const bks = await api.listBackups();
      setBackups(bks);
      setSavedMsg(
        `Đã tạo bản sao lưu ${created.filename} (${formatBytes(created.size_bytes)}, ${created.files_count ?? 0} tệp, có kiểm tra SHA-256).`,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo bản sao lưu.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleVerifyBackup = async (filename: string) => {
    setBusyAction(`verify_${filename}`);
    setError(null);
    setSavedMsg(null);
    try {
      const res = await api.verifyBackup(filename);
      if (res.ok) {
        setSavedMsg(res.message);
      } else {
        setError(res.message);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể xác minh bản sao lưu.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRestoreBackup = async () => {
    if (!restoreTarget || !confirmRestore) return;
    setBusyAction(`restore_${restoreTarget}`);
    setError(null);
    setSavedMsg(null);
    try {
      const res = await api.restoreBackup(restoreTarget, true);
      setRestoreTarget(null);
      setConfirmRestore(false);
      await load();
      setSavedMsg(res.message);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể khôi phục bản sao lưu.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleCleanupTemp = async () => {
    setBusyAction('cleanup');
    setError(null);
    setSavedMsg(null);
    try {
      const res = await api.cleanupTempFiles();
      await load();
      setSavedMsg(res.message);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể dọn tệp tạm.');
    } finally {
      setBusyAction(null);
    }
  };

  if (loading || !form || !data) return <LoadingCard label="Đang tải cài đặt cục bộ..." />;

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Cài đặt &amp; Sao lưu</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Hồ sơ cục bộ Windows, kiểm soát chi phí, sao lưu/khôi phục dữ liệu có kiểm tra toàn vẹn SHA-256 và chẩn đoán hệ thống.
            </p>
          </div>
          <button
            type="button"
            disabled={saving}
            onClick={handleSave}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
          >
            <Icon name="save" className="text-[18px]" />
            <span>{saving ? 'Đang lưu...' : 'Lưu thay đổi'}</span>
          </button>
        </section>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {savedMsg && (
          <div className="p-3 rounded bg-success-container border border-success/40 text-on-success-container font-body text-body-sm flex items-center gap-2">
            <Icon name="check_circle" className="text-success text-[18px]" />
            <span>{savedMsg}</span>
          </div>
        )}

        {/* Local Profile */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">
              Hồ sơ &amp; Không gian làm việc cục bộ
            </h2>
            <Badge tone="secondary">Single-User Local</Badge>
          </header>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Tên hiển thị</span>
              <input
                type="text"
                value={form.creator_name}
                onChange={(e) => setForm({ ...form, creator_name: e.target.value })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Vai trò / Mô tả ngắn</span>
              <input
                type="text"
                value={form.creator_role}
                onChange={(e) => setForm({ ...form, creator_role: e.target.value })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Tên không gian làm việc</span>
              <input
                type="text"
                value={form.workspace_name}
                onChange={(e) => setForm({ ...form, workspace_name: e.target.value })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Múi giờ hiển thị</span>
              <input
                type="text"
                value={form.timezone}
                onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm focus:outline-none focus:border-primary"
              />
            </label>
          </div>
        </Panel>

        {/* Render & Cost Safety Defaults */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <h2 className="font-headline text-title-lg text-on-panel">
            Thông số mặc định &amp; Kiểm soát an toàn chi phí
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Tỷ lệ khung hình mặc định</span>
              <select
                value={form.default_aspect_ratio}
                onChange={(e) => setForm({ ...form, default_aspect_ratio: e.target.value })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              >
                <option value="16:9">16:9 (YouTube ngang)</option>
                <option value="9:16">9:16 (TikTok / Shorts dọc)</option>
                <option value="1:1">1:1 (Vuông)</option>
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Số bản quay (take) tối đa / cảnh</span>
              <input
                type="number"
                min={1}
                max={5}
                value={form.max_takes_per_scene}
                onChange={(e) => setForm({ ...form, max_takes_per_scene: Number(e.target.value) || 2 })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Ngân sách tháng mong muốn (USD)</span>
              <input
                type="number"
                min={0}
                step="0.5"
                value={form.monthly_budget_usd ?? ''}
                onChange={(e) =>
                  setForm({
                    ...form,
                    monthly_budget_usd: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
                placeholder="Ví dụ: 20"
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-md text-on-surface-muted">Ngưỡng cảnh báo ngân sách (%)</span>
              <input
                type="number"
                min={10}
                max={100}
                value={form.budget_warning_percent}
                onChange={(e) => setForm({ ...form, budget_warning_percent: Number(e.target.value) || 80 })}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              />
            </label>
          </div>

          <div className="pt-3 border-t border-border flex flex-col gap-2.5">
            <span className="font-label text-label-md text-secondary">
              Chiến lược tạo video (Video Generation Strategy)
            </span>
            <label className="inline-flex items-start gap-2.5 cursor-pointer font-body text-body-sm text-on-surface">
              <input
                type="checkbox"
                checked={form.prefer_google_flow_subscription ?? true}
                onChange={(e) =>
                  setForm({ ...form, prefer_google_flow_subscription: e.target.checked })
                }
                className="accent-primary mt-0.5"
              />
              <span>
                <strong>Ưu tiên Google Flow Bridge (Google AI Pro Subscription)</strong> làm luồng tạo video mặc định (0 USD phí API).
              </span>
            </label>
            <label className="inline-flex items-start gap-2.5 cursor-pointer font-body text-body-sm text-on-surface">
              <input
                type="checkbox"
                checked={form.enable_paid_video_api ?? false}
                onChange={(e) => setForm({ ...form, enable_paid_video_api: e.target.checked })}
                className="accent-primary mt-0.5"
              />
              <span>
                <strong>Cho phép gọi Video API trả phí riêng (Gemini Veo API / Kling API)</strong> — Tắt theo mặc định; tuyệt đối không tự động chuyển sang provider có billing riêng nếu bạn chưa bật.
              </span>
            </label>
          </div>
        </Panel>

        {/* M9: Backup, Restore & Temp Cleanup */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-headline text-title-lg text-on-panel">
                Sao lưu &amp; Khôi phục dữ liệu (M9)
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">
                Đóng gói an toàn CSDL SQLite (online backup API) cùng toàn bộ media dự án thành tệp ZIP kèm mã kiểm tra SHA-256.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={handleCleanupTemp}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
              >
                <Icon name="cleaning_services" className="text-[16px]" />
                <span>{busyAction === 'cleanup' ? 'Đang dọn...' : 'Dọn tệp tạm'}</span>
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={handleCreateBackup}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary text-on-secondary font-label text-label-lg hover:opacity-90"
              >
                <Icon name="backup" className="text-[17px]" />
                <span>{busyAction === 'backup' ? 'Đang sao lưu...' : 'Tạo bản sao lưu'}</span>
              </button>
            </div>
          </header>

          {restoreTarget && (
            <div className="p-4 rounded bg-[#241D0F] border border-warning/50 flex flex-col gap-2.5">
              <p className="font-body text-body-sm text-[#F6C86E]">
                Bạn đang yêu cầu khôi phục từ bản sao lưu <strong>{restoreTarget}</strong>. Thao tác này sẽ ghi đè CSDL SQLite và media hiện tại bằng bản sao lưu đã chọn.
              </p>
              <label className="inline-flex items-center gap-2 font-label text-label-sm text-on-surface cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmRestore}
                  onChange={(e) => setConfirmRestore(e.target.checked)}
                  className="accent-primary"
                />
                <span>Tôi hiểu và xác nhận khôi phục dữ liệu từ bản sao lưu này.</span>
              </label>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!confirmRestore || busyAction !== null}
                  onClick={handleRestoreBackup}
                  className="px-3 py-1.5 rounded bg-warning text-on-warning font-label text-label-md disabled:opacity-40"
                >
                  Tiến hành khôi phục
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setRestoreTarget(null);
                    setConfirmRestore(false);
                  }}
                  className="px-3 py-1.5 rounded bg-elevated border border-border font-label text-label-md text-on-surface"
                >
                  Hủy
                </button>
              </div>
            </div>
          )}

          {backups.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted py-2">
              Chưa có bản sao lưu cục bộ nào trong thư mục <code className="font-mono">storage/backups</code>.
            </p>
          ) : (
            <div className="flex flex-col gap-2">
              {backups.map((bk) => (
                <div
                  key={bk.filename}
                  className="p-3 rounded bg-background border border-border flex flex-wrap items-center justify-between gap-2"
                >
                  <div className="flex flex-col gap-0.5">
                    <span className="font-mono text-mono-sm text-on-surface">{bk.filename}</span>
                    <span className="font-body text-body-sm text-on-surface-muted">
                      {formatBytes(bk.size_bytes)} · {bk.files_count ?? 0} tệp ·{' '}
                      {formatDateTimeVN(bk.created_at)}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={busyAction !== null}
                      onClick={() => handleVerifyBackup(bk.filename)}
                      className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-success font-label text-label-sm text-on-surface"
                    >
                      Kiểm tra SHA-256
                    </button>
                    <button
                      type="button"
                      disabled={busyAction !== null}
                      onClick={() => {
                        setRestoreTarget(bk.filename);
                        setConfirmRestore(false);
                      }}
                      className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-warning font-label text-label-sm text-warning"
                    >
                      Khôi phục
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      {/* Right Runtime, Security & Diagnostics Column */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        <Panel className="p-gutter-xl flex flex-col gap-3">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">Chẩn đoán hệ thống (M9)</h2>
            <Badge tone="primary">Obsidian Suite</Badge>
          </header>
          <dl className="flex flex-col gap-2 font-body text-body-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-on-surface-muted">Hệ điều hành</dt>
              <dd className="font-mono text-mono-xs text-on-surface text-right">
                {diagnostics?.os_platform ?? 'Windows'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-on-surface-muted">Python</dt>
              <dd className="font-mono text-mono-xs text-on-surface">
                {diagnostics?.python_version ?? '3.12'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-on-surface-muted">SQLite Journal</dt>
              <dd className="font-mono text-mono-xs text-success uppercase">
                {String(diagnostics?.database_status?.journal_mode ?? 'WAL')}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-on-surface-muted">Dung lượng storage</dt>
              <dd className="font-mono text-mono-xs text-on-surface">
                {formatBytes(data.runtime_info.storage_used_bytes)}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-on-surface-muted">FFmpeg cục bộ</dt>
              <dd
                className={`font-mono text-mono-xs ${
                  data.runtime_info.ffmpeg.available ? 'text-success' : 'text-warning'
                }`}
              >
                {data.runtime_info.ffmpeg.available ? 'Sẵn sàng' : 'Chưa phát hiện'}
              </dd>
            </div>
          </dl>
          <div className="pt-2 border-t border-border">
            <span className="font-label text-label-sm text-on-surface-muted block mb-1">
              Thư mục lưu trữ cục bộ:
            </span>
            <code className="font-mono text-[11px] text-on-surface break-all block bg-background p-2 rounded border border-border">
              {data.runtime_info.storage_root}
            </code>
          </div>
        </Panel>

        <Panel className="p-gutter-xl flex flex-col gap-3">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">Hướng dẫn cấu hình API Key</h2>
            <Badge tone={data.runtime_info.gemini_configured ? 'success' : 'warning'}>
              {data.runtime_info.gemini_configured ? 'Đã có Gemini Key' : 'Chưa cấu hình'}
            </Badge>
          </header>
          <ol className="list-decimal list-inside flex flex-col gap-1.5 font-body text-body-sm text-on-surface-muted">
            <li>
              Sao chép tệp <code className="font-mono text-on-surface">.env.example</code> thành{' '}
              <code className="font-mono text-on-surface">.env</code> ở thư mục gốc dự án.
            </li>
            <li>
              Điền <code className="font-mono text-on-surface">GEMINI_API_KEY=...</code> lấy từ Google AI Studio.
            </li>
            <li>
              Khởi động lại backend FastAPI. Khóa chỉ đọc ở server, không bao giờ gửi xuống trình duyệt hay ghi log.
            </li>
          </ol>
        </Panel>
      </aside>
    </div>
  );
}
