import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import type { UsageLedgerItem, UsageSummary } from '../types/api';
import { formatDateTimeVN, formatNumber } from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

const BILLING_LABELS: Record<string, { label: string; tone: 'success' | 'primary' | 'warning' }> = {
  SUBSCRIPTION_CREDITS: { label: 'Gói Pro (0$ API)', tone: 'success' },
  API_BILLING: { label: 'API Billing', tone: 'primary' },
  EXTERNAL_PAID_CREDITS: { label: 'External Credits', tone: 'warning' },
};

export function UsageCostsPage() {
  const [summary, setSummary] = useState<UsageSummary | null>(null);
  const [ledger, setLedger] = useState<UsageLedgerItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, l] = await Promise.all([api.getUsageSummary(), api.listUsageLedger()]);
      setSummary(s);
      setLedger(l);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải dữ liệu mức sử dụng.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingCard label="Đang tải thống kê mức sử dụng thực tế..." />;
  if (error || !summary) return <ErrorBanner message={error || 'Không tải được thống kê.'} onRetry={load} />;

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-col gap-1">
          <h1 className="font-headline text-headline-lg text-on-surface">Mức sử dụng &amp; chi phí</h1>
          <p className="font-body text-body-md text-on-surface-muted">
            Phân tách minh bạch 3 nguồn chi phí: Google AI Pro Subscription Credits (Google Flow), API Billing (Pay-as-you-go), và External Paid Credits.
          </p>
        </section>

        {/* 3-Way Billing Source Separation Cards */}
        {summary.by_billing_source && summary.by_billing_source.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg">
            {summary.by_billing_source.map((bucket) => {
              const meta = BILLING_LABELS[bucket.billing_source] ?? BILLING_LABELS.API_BILLING;
              return (
                <Panel key={bucket.billing_source} className="p-4 flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone={meta.tone}>{meta.label}</Badge>
                    <span className="font-mono text-mono-xs text-on-surface-muted">
                      {bucket.requests} tác vụ
                    </span>
                  </div>
                  <h3 className="font-headline text-title-md text-on-surface">{bucket.label}</h3>
                  <div className="font-mono text-title-lg text-on-surface tabular-nums">
                    {bucket.billing_source === 'SUBSCRIPTION_CREDITS'
                      ? '$0.00 phí API'
                      : `${formatNumber(bucket.total_tokens)} tokens`}
                  </div>
                  <p className="font-body text-body-sm text-on-surface-muted">{bucket.note}</p>
                </Panel>
              );
            })}
          </div>
        )}

        {/* Summary Metric Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-gutter-lg">
          <Panel className="p-4 flex flex-col gap-1">
            <span className="font-body text-body-sm text-on-surface-muted">Lượt gọi API Billing</span>
            <span className="font-mono text-[22px] font-semibold text-on-surface tabular-nums">
              {formatNumber(summary.api_billing_requests ?? summary.total_requests)}
            </span>
          </Panel>
          <Panel className="p-4 flex flex-col gap-1">
            <span className="font-body text-body-sm text-on-surface-muted">Tác vụ Google AI Pro</span>
            <span className="font-mono text-[22px] font-semibold text-success tabular-nums">
              {formatNumber(summary.subscription_requests ?? 0)}
            </span>
          </Panel>
          <Panel className="p-4 flex flex-col gap-1">
            <span className="font-body text-body-sm text-on-surface-muted">Tổng Token API</span>
            <span className="font-mono text-[22px] font-semibold text-primary tabular-nums">
              {formatNumber(summary.total_tokens)}
            </span>
          </Panel>
          <Panel className="p-4 flex flex-col gap-1">
            <span className="font-body text-body-sm text-on-surface-muted">Chi phí API ước tính</span>
            <span className="font-mono text-title-lg text-on-surface tabular-nums pt-1">
              {summary.total_estimated_cost_usd !== null
                ? `$${summary.total_estimated_cost_usd.toFixed(4)}`
                : 'Chưa xác định'}
            </span>
          </Panel>
        </div>

        {/* Ledger Table */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">Nhật ký sử dụng theo yêu cầu</h2>
            <Badge tone="neutral">{ledger.length} bản ghi</Badge>
          </header>

          {ledger.length === 0 ? (
            <EmptyState
              icon="monitoring"
              title="Chưa có dữ liệu sử dụng"
              description="Mọi lượt gọi Gemini API (API Billing) và các clip tạo từ Google Flow (Google AI Pro Subscription) sẽ được ghi nhận tách biệt rõ ràng tại đây."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border font-label text-label-sm uppercase text-on-surface-muted">
                    <th className="py-2.5 pr-4">Thời điểm</th>
                    <th className="py-2.5 pr-4">Dự án</th>
                    <th className="py-2.5 pr-4">Nguồn chi phí</th>
                    <th className="py-2.5 pr-4">Provider / Model</th>
                    <th className="py-2.5 pr-4 text-right">Token (Vào / Ra)</th>
                    <th className="py-2.5 text-right">Phí API</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border font-body text-body-sm">
                  {ledger.map((row) => {
                    const binfo = BILLING_LABELS[row.billing_source ?? 'API_BILLING'] ?? BILLING_LABELS.API_BILLING;
                    const isSub = row.billing_source === 'SUBSCRIPTION_CREDITS';
                    return (
                      <tr key={row.id}>
                        <td className="py-3 pr-4 font-mono text-mono-xs text-on-surface-muted whitespace-nowrap">
                          {formatDateTimeVN(row.recorded_at)}
                        </td>
                        <td className="py-3 pr-4 text-on-surface">
                          {row.project_title ?? 'Không gắn dự án'}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge tone={binfo.tone}>{binfo.label}</Badge>
                        </td>
                        <td className="py-3 pr-4 font-mono text-mono-xs text-secondary">
                          {row.provider} · {row.model}
                        </td>
                        <td className="py-3 pr-4 font-mono text-mono-xs text-right tabular-nums">
                          {isSub
                            ? '— (Thủ công Flow)'
                            : `${formatNumber(row.input_tokens)} / ${formatNumber(row.output_tokens)}`}
                        </td>
                        <td className="py-3 font-mono text-mono-xs text-right text-on-surface-muted">
                          {isSub
                            ? '$0.00'
                            : row.actual_cost_usd !== null
                              ? `$${row.actual_cost_usd.toFixed(4)}`
                              : 'Chưa xác định'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>

      {/* Right Budget & Transparency Column */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        <Panel className="p-gutter-xl flex flex-col gap-3">
          <header className="flex items-center justify-between">
            <h2 className="font-headline text-title-lg text-on-panel">Ngân sách API cá nhân</h2>
            <Link to="/settings" className="font-label text-label-md text-primary hover:underline">
              Chỉnh sửa
            </Link>
          </header>
          <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
            <span className="font-body text-body-sm text-on-surface-muted">Hạn mức chi tiêu API tháng</span>
            <span className="font-mono text-title-lg text-on-surface tabular-nums">
              {summary.monthly_budget_usd !== null
                ? `$${summary.monthly_budget_usd.toFixed(2)} USD`
                : 'Chưa thiết lập'}
            </span>
            <span className="font-body text-body-sm text-on-surface-muted">
              Ngưỡng cảnh báo: {summary.budget_warning_percent}%
            </span>
          </div>
          <div className="p-3 rounded bg-success-container/50 border border-success/40 flex items-start gap-2 text-on-success-container font-body text-body-sm">
            <Icon name="verified" className="text-success text-[18px] mt-0.5 shrink-0" />
            <span>
              Các video tạo bằng <strong>Google AI Pro</strong> qua <strong>Google Flow Bridge</strong> luôn ghi nhận <strong>$0.00 phí API</strong> và không cộng dồn vào ngân sách API Billing.
            </span>
          </div>
          <p className="font-body text-body-sm text-on-surface-muted">{summary.pricing_note}</p>
        </Panel>
      </aside>
    </div>
  );
}
