import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { ProviderConfig, ProviderTestResult } from '../types/api';
import { formatDateTimeVN, IMPLEMENTATION_STATUS_LABELS } from '../utils/format';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

export function AiProvidersPage() {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>('gemini_text');
  const [modelInput, setModelInput] = useState('');
  const [regionInput, setRegionInput] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<ProviderTestResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listProviders();
      setProviders(list);
      const current = list.find((p) => p.provider_key === selectedKey) ?? list[0];
      if (current) {
        setSelectedKey(current.provider_key);
        setModelInput(current.default_model ?? '');
        setRegionInput(current.region ?? '');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách nhà cung cấp AI.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const selected = providers.find((p) => p.provider_key === selectedKey) ?? null;

  const handleSelect = (p: ProviderConfig) => {
    setSelectedKey(p.provider_key);
    setModelInput(p.default_model ?? '');
    setRegionInput(p.region ?? '');
    setTestResult(null);
    setMessage(null);
  };

  const handleSave = async () => {
    if (!selected) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await api.updateProvider(selected.provider_key, {
        default_model: modelInput,
        region: regionInput,
      });
      setProviders((prev) => prev.map((p) => (p.provider_key === updated.provider_key ? updated : p)));
      setMessage('Đã lưu cấu hình nhà cung cấp vào SQLite.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu cấu hình.');
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    if (!selected) return;
    setTesting(true);
    setError(null);
    setTestResult(null);
    try {
      const res = await api.testProvider(selected.provider_key);
      setTestResult(res);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kiểm tra kết nối thất bại.');
    } finally {
      setTesting(false);
    }
  };

  if (loading) return <LoadingCard label="Đang tải cấu hình nhà cung cấp AI..." />;

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Nhà cung cấp AI</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Trạng thái thực tế của từng provider adapter, khóa xác thực lưu tại backend (`.env`) và kiểm tra kết nối trực tiếp.
            </p>
          </div>
          <button
            type="button"
            disabled={testing || !selected}
            onClick={handleTest}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-elevated border border-border hover:border-primary font-label text-label-lg text-on-surface"
          >
            <Icon name="wifi_tethering" className="text-[18px]" />
            <span>{testing ? 'Đang kiểm tra...' : 'Kiểm tra kết nối'}</span>
          </button>
        </section>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
          {providers.map((p) => {
            const impl = IMPLEMENTATION_STATUS_LABELS[p.implementation_status] ?? {
              label: p.implementation_status,
              tone: 'neutral' as const,
            };
            const isSelected = p.provider_key === selectedKey;
            return (
              <article
                key={p.provider_key}
                onClick={() => handleSelect(p)}
                className={`cursor-pointer bg-panel rounded-md p-5 border flex flex-col justify-between gap-4 transition-colors duration-state-change ${
                  isSelected ? 'border-primary bg-elevated/30' : 'border-border hover:border-secondary/60'
                }`}
              >
                <div className="flex flex-col gap-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-10 h-10 rounded bg-elevated border border-border flex items-center justify-center shrink-0">
                        <Icon
                          name={p.capability === 'TEXT' ? 'psychology' : p.capability === 'LOCAL_RENDER' ? 'terminal' : 'hub'}
                          className={p.configured ? 'text-success text-[20px]' : 'text-primary text-[20px]'}
                        />
                      </div>
                      <div className="min-w-0">
                        <h2 className="font-headline text-title-lg text-on-panel leading-snug">{p.display_name}</h2>
                        <span className="font-mono text-mono-xs text-on-surface-muted">
                          {p.capability} · {p.extra_config_json?.milestone ?? 'Core'}
                        </span>
                      </div>
                    </div>
                    <Badge tone={p.configured ? 'success' : impl.tone}>
                      {p.configured ? 'Đã cấu hình' : p.implementation_status === 'IMPLEMENTED' ? 'Chờ API Key' : impl.label}
                    </Badge>
                  </div>

                  <p className="font-body text-body-sm text-on-surface-muted">
                    {p.extra_config_json?.description ?? 'Adapter nhà cung cấp AI.'}
                  </p>
                </div>

                <div className="flex items-center justify-between gap-3 pt-3 border-t border-border font-mono text-mono-xs">
                  <span className="text-on-surface-muted truncate min-w-0">
                    {p.masked_credential
                      ? `Key: ${p.masked_credential}`
                      : p.credential_env_var
                        ? `Env: ${p.credential_env_var}`
                        : 'Không cần API Key'}
                  </span>
                  <span className="text-secondary shrink-0">
                    {p.last_test_latency_ms !== null ? `${p.last_test_latency_ms}ms` : 'Chưa đo'}
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      </div>

      {/* Right Config Panel (4 cols) */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">
              {selected ? `Cấu hình ${selected.display_name}` : 'Chi tiết nhà cung cấp'}
            </h2>
          </header>

          {selected && (
            <>
              <div className="p-3 rounded bg-background border border-border flex flex-col gap-1.5">
                <span className="font-label text-label-sm uppercase text-on-surface-muted">
                  Bảo mật khóa API (Backend Only)
                </span>
                <p className="font-body text-body-sm text-on-surface-muted">
                  API key không bao giờ gửi xuống trình duyệt hoặc lưu trong LocalStorage. Hãy cấu hình biến{' '}
                  <code className="font-mono text-on-surface">{selected.credential_env_var ?? 'N/A'}</code>{' '}
                  trong tệp <code className="font-mono text-on-surface">.env</code> ở thư mục gốc rồi khởi động lại backend.
                </p>
                <div className="font-mono text-mono-xs text-on-surface pt-1">
                  Trạng thái khóa:{' '}
                  <span className={selected.configured ? 'text-success' : 'text-warning'}>
                    {selected.configured
                      ? `Đã nạp (${selected.masked_credential ?? 'OK'})`
                      : 'Chưa phát hiện trong .env'}
                  </span>
                </div>
              </div>

              <div className="flex flex-col gap-3">
                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-md text-on-surface-muted">Model ID mặc định</span>
                  <input
                    type="text"
                    value={modelInput}
                    onChange={(e) => setModelInput(e.target.value)}
                    placeholder="Ví dụ: gemini-2.5-flash"
                    className="h-10 px-3 rounded bg-background border border-border font-mono text-mono-sm text-on-surface focus:outline-none focus:border-primary"
                  />
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-md text-on-surface-muted">Khu vực / Ghi chú endpoint</span>
                  <input
                    type="text"
                    value={regionInput}
                    onChange={(e) => setRegionInput(e.target.value)}
                    placeholder="global"
                    className="h-10 px-3 rounded bg-background border border-border font-body text-body-md text-on-surface focus:outline-none focus:border-primary"
                  />
                </label>
              </div>

              {message && (
                <div className="p-2.5 rounded bg-success-container text-on-success-container font-body text-body-sm">
                  {message}
                </div>
              )}

              {testResult && (
                <div
                  className={`p-3 rounded border font-body text-body-sm flex flex-col gap-2 ${
                    testResult.ok
                      ? 'bg-success-container/60 border-success/40 text-on-success-container'
                      : 'bg-[#291212] border-error/40 text-[#FFB4AE]'
                  }`}
                >
                  <span>{testResult.message}</span>
                  {testResult.available_models.length > 0 && (
                    <div className="flex flex-col gap-1 pt-1">
                      <span className="font-label text-label-sm">Mô hình khả dụng từ tài khoản của bạn (bấm để chọn):</span>
                      <div className="flex flex-wrap gap-1.5">
                        {testResult.available_models.slice(0, 10).map((m) => (
                          <button
                            key={m}
                            type="button"
                            onClick={() => setModelInput(m)}
                            className="px-2 py-0.5 rounded bg-background/80 border border-border hover:border-primary font-mono text-[11px] text-on-surface"
                          >
                            {m}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              <div className="flex flex-col gap-2 pt-2">
                <button
                  type="button"
                  disabled={saving}
                  onClick={handleSave}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
                >
                  <Icon name="save" className="text-[18px]" />
                  <span>{saving ? 'Đang lưu...' : 'Lưu cấu hình'}</span>
                </button>
                <button
                  type="button"
                  disabled={testing}
                  onClick={handleTest}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
                >
                  <Icon name="speed" className="text-[18px]" />
                  <span>{testing ? 'Đang kiểm tra kết nối thật...' : 'Kiểm tra kết nối & độ trễ'}</span>
                </button>
              </div>

              {selected.last_tested_at && (
                <p className="font-mono text-mono-xs text-on-surface-muted pt-2 border-t border-border">
                  Lần kiểm tra gần nhất: {formatDateTimeVN(selected.last_tested_at)} · {selected.last_test_status}
                </p>
              )}
            </>
          )}
        </Panel>
      </aside>
    </div>
  );
}
