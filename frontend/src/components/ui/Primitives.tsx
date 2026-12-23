import type { ReactNode } from 'react';

export function Icon({
  name,
  className = 'text-[18px]',
  filled = false,
}: {
  name: string;
  className?: string;
  filled?: boolean;
}) {
  return (
    <span
      className={`material-symbols-outlined ${filled ? 'filled' : ''} ${className}`}
      aria-hidden="true"
    >
      {name}
    </span>
  );
}

const BADGE_STYLES: Record<string, string> = {
  neutral: 'bg-elevated text-on-surface-muted border border-border',
  primary: 'bg-primary-container text-on-primary-container border border-primary/30',
  secondary: 'bg-secondary-container text-on-secondary-container border border-secondary/30',
  success: 'bg-success-container text-on-success-container border border-success/30',
  warning: 'bg-[#36270B] text-[#F6C86E] border border-warning/40',
  error: 'bg-[#3A1412] text-[#FF9B95] border border-error/40',
};

export function Badge({
  children,
  tone = 'neutral',
  mono = false,
  className = '',
}: {
  children: ReactNode;
  tone?: 'neutral' | 'primary' | 'secondary' | 'success' | 'warning' | 'error';
  mono?: boolean;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-sm whitespace-nowrap shrink-0 ${
        mono ? 'font-mono text-mono-xs tabular-nums' : 'font-label text-label-sm'
      } ${BADGE_STYLES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function Panel({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`bg-panel border border-border rounded-md ${className}`}>
      {children}
    </section>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  milestoneBadge,
  action,
}: {
  icon: string;
  title: string;
  description: string;
  milestoneBadge?: string;
  action?: ReactNode;
}) {
  return (
    <div className="bg-panel border border-border rounded-md p-8 flex flex-col items-center justify-center text-center gap-4 min-h-[280px]">
      <div className="w-12 h-12 rounded-md bg-elevated border border-border flex items-center justify-center text-primary">
        <Icon name={icon} className="text-[24px]" />
      </div>
      {milestoneBadge && <Badge tone="secondary">{milestoneBadge}</Badge>}
      <div className="max-w-lg flex flex-col gap-1.5">
        <h3 className="font-headline text-headline-md text-on-surface">{title}</h3>
        <p className="font-body text-body-md text-on-surface-muted">{description}</p>
      </div>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}

export function ErrorBanner({
  title = 'Không thể thực hiện yêu cầu',
  message,
  detail,
  onRetry,
  action,
}: {
  title?: string;
  message: string;
  detail?: string;
  onRetry?: () => void;
  action?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="bg-[#291212] border border-error/50 rounded-md p-4 flex flex-col gap-2 text-on-surface"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Icon name="error" className="text-error text-[20px] mt-0.5 shrink-0" />
          <div className="flex flex-col gap-1">
            <span className="font-label text-label-lg text-[#FFB4AE]">{title}</span>
            <p className="font-body text-body-md text-on-surface">{message}</p>
            {detail && (
              <p className="font-mono text-mono-xs text-on-surface-muted break-all">{detail}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="px-3 py-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface transition-colors duration-state-change"
            >
              Thử lại
            </button>
          )}
          {action}
        </div>
      </div>
    </div>
  );
}

export function LoadingCard({ label = 'Đang tải dữ liệu...' }: { label?: string }) {
  return (
    <div className="bg-panel border border-border rounded-md p-8 flex items-center justify-center gap-3 text-on-surface-muted">
      <Icon name="progress_activity" className="text-primary text-[20px] animate-spin" />
      <span className="font-body text-body-md">{label}</span>
    </div>
  );
}
