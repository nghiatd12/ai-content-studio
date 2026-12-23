import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../../api/client';
import type { HealthResponse } from '../../types/api';
import { getInitials } from '../../utils/format';
import { Icon } from '../ui/Primitives';

interface NavItem {
  path: string;
  label: string;
  icon: string;
  group: string;
  showJobBadge?: boolean;
}

const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: 'KHÔNG GIAN LÀM VIỆC',
    items: [
      { path: '/', label: 'Tổng quan', icon: 'space_dashboard', group: 'Không gian làm việc' },
      { path: '/knowledge-studio', label: 'Studio kiến thức', icon: 'menu_book', group: 'Không gian làm việc' },
      { path: '/ai-film-studio', label: 'Studio phim AI', icon: 'theaters', group: 'Không gian làm việc' },
      { path: '/projects', label: 'Dự án', icon: 'folder_open', group: 'Không gian làm việc' },
    ],
  },
  {
    title: 'SẢN XUẤT',
    items: [
      { path: '/storyboard-studio', label: 'Studio phân cảnh', icon: 'view_carousel', group: 'Sản xuất' },
      { path: '/visual-studio', label: 'Studio hình ảnh', icon: 'auto_awesome', group: 'Sản xuất' },
      {
        path: '/generation-center',
        label: 'Trung tâm tạo nội dung',
        icon: 'bolt',
        group: 'Sản xuất',
        showJobBadge: true,
      },
      { path: '/video-library', label: 'Thư viện video', icon: 'video_library', group: 'Sản xuất' },
    ],
  },
  {
    title: 'THƯ VIỆN SÁNG TẠO',
    items: [
      { path: '/video-reference-lab', label: 'Phân tích video', icon: 'science', group: 'Thư viện sáng tạo' },
      { path: '/video-analysis-report', label: 'Báo cáo phân tích', icon: 'bookmarks', group: 'Thư viện sáng tạo' },
      { path: '/creative-knowledge-base', label: 'Kho kiến thức sáng tạo', icon: 'psychology', group: 'Thư viện sáng tạo' },
      { path: '/knowledge-detail', label: 'Chi tiết kiến thức', icon: 'style', group: 'Thư viện sáng tạo' },
      {
        path: '/create-from-learned-knowledge',
        label: 'Tạo từ kiến thức',
        icon: 'auto_fix_high',
        group: 'Thư viện sáng tạo',
      },
    ],
  },
  {
    title: 'HỆ THỐNG',
    items: [
      { path: '/ai-providers', label: 'Nhà cung cấp AI', icon: 'hub', group: 'Hệ thống' },
      { path: '/usage-costs', label: 'Mức sử dụng & chi phí', icon: 'monitoring', group: 'Hệ thống' },
      { path: '/settings', label: 'Cài đặt', icon: 'tune', group: 'Hệ thống' },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export function AppShell({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [profileName, setProfileName] = useState('Người sáng tạo cục bộ');
  const [profileRole, setProfileRole] = useState('Studio cá nhân · Windows Local');
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    let mounted = true;
    const loadShellStatus = async () => {
      try {
        const [h, s] = await Promise.all([api.getHealth(), api.getSettings()]);
        if (!mounted) return;
        setHealth(h);
        setHealthError(false);
        setProfileName(s.settings.creator_name);
        setProfileRole(s.settings.creator_role);
      } catch {
        if (!mounted) return;
        setHealthError(true);
      }
    };
    void loadShellStatus();
    const timer = window.setInterval(() => {
      void api
        .getHealth()
        .then((h) => {
          if (mounted) {
            setHealth(h);
            setHealthError(false);
          }
        })
        .catch(() => {
          if (mounted) setHealthError(true);
        });
    }, 30000);
    return () => {
      mounted = false;
      window.clearInterval(timer);
    };
  }, [location.pathname]);

  const activeItem =
    ALL_NAV_ITEMS.find((item) =>
      item.path === '/'
        ? location.pathname === '/'
        : location.pathname.startsWith(item.path),
    ) ?? ALL_NAV_ITEMS[0];

  const activeJobCount = health?.worker.active_or_queued_jobs ?? 0;
  const geminiConfigured = Boolean(
    health?.providers.find((p) => p.provider_key === 'gemini_text')?.configured,
  );

  const handleGlobalSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    navigate(q ? `/projects?q=${encodeURIComponent(q)}` : '/projects');
  };

  return (
    <div className="min-h-screen flex bg-background text-on-background">
      {/* Fixed 240px Obsidian Suite Left Sidebar */}
      <aside className="w-60 shrink-0 bg-sidebar border-r border-border flex flex-col justify-between sticky top-0 h-screen overflow-y-auto">
        <div className="flex flex-col gap-3.5 p-3.5">
          {/* Brand Mark */}
          <Link to="/" className="flex items-center gap-3 px-2 pt-1 group">
            <div className="w-8 h-8 rounded bg-primary-container border border-border flex items-center justify-center shrink-0">
              <Icon name="movie_edit" filled className="text-primary text-[18px]" />
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-title text-title-md text-on-sidebar leading-tight truncate">
                AI Content Studio
              </span>
              <span className="font-mono text-mono-xs text-on-surface-muted truncate">
                v{health?.version ?? '0.2.0'} · Local
              </span>
            </div>
          </Link>

          {/* Navigation Groups */}
          <nav aria-label="Điều hướng chính" className="flex flex-col gap-3.5">
            {NAV_GROUPS.map((group) => (
              <div key={group.title} className="flex flex-col gap-0.5">
                <span className="font-label text-[11px] font-semibold tracking-wider uppercase text-on-surface-muted px-2 pb-0.5">
                  {group.title}
                </span>
                {group.items.map((item) => (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={item.path === '/'}
                    className={({ isActive }) =>
                      `flex items-center justify-between gap-2 px-2.5 py-1.5 rounded transition-colors duration-state-change ease-state-change ${
                        isActive
                          ? 'bg-elevated text-on-elevated border border-border'
                          : 'text-on-surface-muted border border-transparent hover:bg-panel hover:text-on-surface'
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon
                            name={item.icon}
                            filled={isActive}
                            className={`text-[18px] shrink-0 ${
                              isActive ? 'text-primary' : 'text-on-surface-muted'
                            }`}
                          />
                          <span
                            className={`truncate ${
                              isActive
                                ? 'font-label text-label-lg text-on-elevated'
                                : 'font-label text-label-md'
                            }`}
                          >
                            {item.label}
                          </span>
                        </span>
                        {item.showJobBadge && activeJobCount > 0 && (
                          <span
                            role="status"
                            aria-label={`${activeJobCount} tác vụ đang xử lý`}
                            className="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full bg-primary-container text-on-primary-container font-mono text-[11px] tabular-nums"
                          >
                            {activeJobCount}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                ))}
              </div>
            ))}
          </nav>
        </div>

        {/* Local Creator Footer (Single-user Windows Local) */}
        <div className="p-3 border-t border-border">
          <Link
            to="/settings"
            className="flex items-center gap-3 p-2 rounded bg-panel border border-border hover:border-primary/60 transition-colors duration-state-change"
          >
            <div className="w-8 h-8 rounded-full bg-primary-container border border-border flex items-center justify-center shrink-0">
              <span className="font-label text-label-md text-on-primary-container">
                {getInitials(profileName)}
              </span>
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-label text-label-md text-on-surface truncate">
                {profileName}
              </span>
              <span className="font-body text-body-sm text-on-surface-muted truncate">
                {profileRole}
              </span>
            </div>
          </Link>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 bg-background">
        {/* 56px Top Utility Bar */}
        <header className="h-14 shrink-0 bg-sidebar border-b border-border px-page-margin flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-2 min-w-0">
            <span className="font-label text-label-md text-on-surface-muted truncate">
              {activeItem.group}
            </span>
            <Icon name="chevron_right" className="text-on-surface-muted text-[16px] shrink-0" />
            <span className="font-label text-label-lg text-on-surface truncate">
              {activeItem.label}
            </span>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {/* Search projects */}
            <form onSubmit={handleGlobalSearch} className="relative w-64 hidden md:block">
              <Icon
                name="search"
                className="text-on-surface-muted text-[16px] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              />
              <input
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Tìm dự án, kịch bản..."
                aria-label="Tìm dự án trong không gian làm việc"
                className="w-full h-9 pl-9 pr-3 rounded bg-panel border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-muted focus:outline-none focus:border-primary"
              />
            </form>

            {/* Real Backend & Gemini Status Pill */}
            <Link
              to="/ai-providers"
              className="hidden sm:flex items-center gap-2 px-3 h-9 rounded bg-panel border border-border hover:border-primary/60 transition-colors duration-state-change"
              title="Trạng thái thực tế của Backend và Gemini API"
            >
              <span
                role="status"
                className={`inline-block w-2 h-2 rounded-full ${
                  healthError
                    ? 'bg-error'
                    : geminiConfigured
                      ? 'bg-success'
                      : 'bg-warning'
                }`}
              />
              <span className="font-label text-label-md text-on-surface whitespace-nowrap">
                {healthError
                  ? 'Mất kết nối Backend'
                  : geminiConfigured
                    ? 'Backend & Gemini sẵn sàng'
                    : 'Local sẵn sàng · Chưa có Gemini Key'}
              </span>
            </Link>

            <Link
              to="/generation-center"
              aria-label="Trung tâm tác vụ AI"
              className="inline-flex items-center justify-center w-9 h-9 rounded bg-panel text-on-surface-muted border border-border hover:bg-elevated hover:text-on-surface transition-colors duration-state-change"
            >
              <Icon name="notifications" className="text-[18px]" />
            </Link>
          </div>
        </header>

        {/* Fluid Content Workspace */}
        <main className="flex-1 p-page-margin">{children}</main>
      </div>
    </div>
  );
}
