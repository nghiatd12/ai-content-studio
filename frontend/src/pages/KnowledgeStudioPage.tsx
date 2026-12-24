import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import type {
  AudioModeType,
  ContentMode,
  ContentStyleApplicationItem,
  PlatformType,
  ProjectDetail,
  ProjectListItem,
  ScriptData,
  ScriptSection,
  ScriptVersion,
  SourceType,
} from '../types/api';
import {
  CONTENT_MODE_LABELS,
  formatDateTimeVN,
  formatDuration,
  formatNumber,
  PLATFORM_LABELS,
  PROJECT_STATUS_LABELS,
} from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

interface BriefFormState {
  title: string;
  platform: PlatformType;
  aspect_ratio: string;
  target_duration_sec: number;
  language: string;
  topic: string;
  category: string;
  target_audience: string;
  tone: string;
  content_mode: ContentMode;
  narration_style: string;
  visual_style: string;
  additional_instructions: string;
}

const DEFAULT_BRIEF_FORM: BriefFormState = {
  title: '',
  platform: 'YOUTUBE',
  aspect_ratio: '16:9',
  target_duration_sec: 300,
  language: 'vi',
  topic: '',
  category: 'Công nghệ & Khoa học',
  target_audience: 'Người yêu công nghệ và học hỏi kiến thức mới',
  tone: 'Chuyên nghiệp, dễ hiểu, có chiều sâu',
  content_mode: 'KNOWLEDGE_BASED',
  narration_style: 'Kể chuyện trực quan, gần gũi',
  visual_style: 'Tài liệu hiện đại, hình ảnh minh họa sắc nét',
  additional_instructions: '',
};

function countWords(text: string): number {
  return text
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;
}

export function KnowledgeStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [activeProject, setActiveProject] = useState<ProjectDetail | null>(null);
  const [scriptData, setScriptData] = useState<ScriptData | null>(null);
  const [styleApplications, setStyleApplications] = useState<ContentStyleApplicationItem[]>([]);

  const [form, setForm] = useState<BriefFormState>(DEFAULT_BRIEF_FORM);
  const [sections, setSections] = useState<ScriptSection[]>([]);
  const [scriptTitle, setScriptTitle] = useState('');
  const [customPrompt, setCustomPrompt] = useState('');

  // UI states
  const [loadingList, setLoadingList] = useState(true);
  const [loadingProject, setLoadingProject] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newProjectTitle, setNewProjectTitle] = useState('');
  const [newProjectTopic, setNewProjectTopic] = useState('');
  const [newProjectPlatform, setNewProjectPlatform] = useState<PlatformType>('YOUTUBE');
  const [newProjectMode, setNewProjectMode] = useState<ContentMode>('KNOWLEDGE_BASED');
  const [newProjectAudioMode, setNewProjectAudioMode] = useState<AudioModeType>('NARRATION');
  const [creating, setCreating] = useState(false);

  const [savingBrief, setSavingBrief] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [savingScript, setSavingScript] = useState(false);
  const [rewritingSectionId, setRewritingSectionId] = useState<string | null>(null);
  const [approving, setApproving] = useState(false);
  const [showBriefConfig, setShowBriefConfig] = useState(true);

  // Version comparison
  const [showCompare, setShowCompare] = useState(false);
  const [compareLeftId, setCompareLeftId] = useState<string>('');
  const [compareRightId, setCompareRightId] = useState<string>('');

  // Add source form
  const [showAddSource, setShowAddSource] = useState(false);
  const [srcTitle, setSrcTitle] = useState('');
  const [srcType, setSrcType] = useState<SourceType>('USER_NOTE');
  const [srcUrl, setSrcUrl] = useState('');
  const [srcExcerpt, setSrcExcerpt] = useState('');
  const [addingSource, setAddingSource] = useState(false);

  // Banners
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string; code?: string } | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [lastUsageNote, setLastUsageNote] = useState<string | null>(null);

  const loadProjectList = async (selectId?: string) => {
    setLoadingList(true);
    try {
      const list = await api.listProjects({ project_type: 'KNOWLEDGE' });
      setProjects(list);
      const paramId = selectId ?? searchParams.get('projectId');
      if (paramId && list.some((p) => p.id === paramId)) {
        await loadProjectDetail(paramId);
      } else if (list.length > 0 && !activeProject) {
        await loadProjectDetail(list[0].id);
      } else if (list.length === 0) {
        setActiveProject(null);
        setScriptData(null);
        setSections([]);
      }
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể tải danh sách dự án kiến thức.',
      });
    } finally {
      setLoadingList(false);
    }
  };

  const syncFromScript = (s: ScriptData, fallbackTitle: string) => {
    setScriptData(s);
    const cur = s.current_version;
    setSections(cur ? cur.structured_sections_json : []);
    setScriptTitle(cur?.title || fallbackTitle);
    if (s.versions.length >= 2) {
      setCompareRightId(s.versions[0].id);
      setCompareLeftId(s.versions[1].id);
    } else if (s.versions.length === 1) {
      setCompareRightId(s.versions[0].id);
      setCompareLeftId(s.versions[0].id);
    }
  };

  const loadProjectDetail = async (id: string) => {
    setLoadingProject(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const [detail, script, apps] = await Promise.all([
        api.getProject(id),
        api.getScript(id),
        api.listProjectStyleApplications(id).catch(() => []),
      ]);
      setActiveProject(detail);
      setStyleApplications(apps);
      setSearchParams({ projectId: detail.id });
      setForm({
        title: detail.title,
        platform: detail.platform,
        aspect_ratio: detail.aspect_ratio,
        target_duration_sec: detail.target_duration_sec,
        language: detail.language,
        topic: detail.brief?.topic ?? '',
        category: detail.brief?.category ?? 'Công nghệ & Khoa học',
        target_audience: detail.brief?.target_audience ?? 'Người xem phổ thông',
        tone: detail.brief?.tone ?? 'Chuyên nghiệp, dễ hiểu',
        content_mode: detail.brief?.content_mode ?? 'KNOWLEDGE_BASED',
        narration_style: detail.brief?.narration_style ?? 'Kể chuyện trực quan',
        visual_style: detail.brief?.visual_style ?? 'Tài liệu hiện đại',
        additional_instructions: detail.brief?.additional_instructions ?? '',
      });
      syncFromScript(script, detail.title);
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể tải chi tiết dự án.',
      });
    } finally {
      setLoadingProject(false);
    }
  };

  useEffect(() => {
    if (searchParams.get('new') === '1') {
      setShowCreateModal(true);
    }
    void loadProjectList();
  }, []);

  const handleCreateProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!newProjectTitle.trim()) return;
    setCreating(true);
    setErrorBanner(null);
    try {
      const created = await api.createProject({
        title: newProjectTitle.trim(),
        project_type: 'KNOWLEDGE',
        platform: newProjectPlatform,
        aspect_ratio: newProjectPlatform === 'TIKTOK' || newProjectPlatform === 'SHORTS' ? '9:16' : '16:9',
        target_duration_sec: newProjectPlatform === 'TIKTOK' || newProjectPlatform === 'SHORTS' ? 60 : 300,
        language: 'vi',
        audio_mode: newProjectAudioMode,
        brief: {
          topic: newProjectTopic.trim() || newProjectTitle.trim(),
          content_mode: newProjectMode,
        },
      });
      setShowCreateModal(false);
      setNewProjectTitle('');
      setNewProjectTopic('');
      setSuccessMsg(`Đã tạo dự án "${created.title}" trong SQLite.`);
      await loadProjectList(created.id);
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể tạo dự án mới.',
      });
    } finally {
      setCreating(false);
    }
  };

  const handleSaveBrief = async () => {
    if (!activeProject) return;
    setSavingBrief(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = await api.updateProject(activeProject.id, {
        title: form.title,
        platform: form.platform,
        aspect_ratio: form.aspect_ratio,
        target_duration_sec: form.target_duration_sec,
        language: form.language,
        brief: {
          topic: form.topic,
          category: form.category,
          target_audience: form.target_audience,
          tone: form.tone,
          content_mode: form.content_mode,
          narration_style: form.narration_style,
          visual_style: form.visual_style,
          additional_instructions: form.additional_instructions || null,
        },
      });
      setActiveProject(updated);
      setSuccessMsg('Đã lưu cấu hình chủ đề và brief.');
      const list = await api.listProjects({ project_type: 'KNOWLEDGE' });
      setProjects(list);
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể lưu cấu hình dự án.',
      });
    } finally {
      setSavingBrief(false);
    }
  };

  const handleGenerateScript = async () => {
    if (!activeProject) return;
    setGenerating(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      // Persist latest form edits first so Gemini always reads current configuration
      await api.updateProject(activeProject.id, {
        title: form.title,
        platform: form.platform,
        aspect_ratio: form.aspect_ratio,
        target_duration_sec: form.target_duration_sec,
        language: form.language,
        brief: {
          topic: form.topic,
          category: form.category,
          target_audience: form.target_audience,
          tone: form.tone,
          content_mode: form.content_mode,
          narration_style: form.narration_style,
          visual_style: form.visual_style,
          additional_instructions: form.additional_instructions || null,
        },
      });
      const res = await api.generateScript(activeProject.id, {
        custom_instruction: customPrompt.trim() || undefined,
      });
      syncFromScript(res.script, form.title);
      const detail = await api.getProject(activeProject.id);
      setActiveProject(detail);
      const list = await api.listProjects({ project_type: 'KNOWLEDGE' });
      setProjects(list);
      const tokens = res.usage?.total_tokens;
      setLastUsageNote(
        `Model: ${res.model}${tokens ? ` · ${formatNumber(tokens)} token` : ''}`,
      );
      setSuccessMsg(
        `Gemini đã tạo thành công kịch bản phiên bản v${res.script.current_version?.version_no ?? 1}.`,
      );
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorBanner({
          code: err.code,
          message: err.message,
          detail: err.detail,
        });
      } else {
        setErrorBanner({
          message: err instanceof Error ? err.message : 'Lỗi khi gọi Gemini API.',
        });
      }
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveScript = async (asNewVersion: boolean) => {
    if (!activeProject) return;
    setSavingScript(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      const updated = asNewVersion
        ? await api.createScriptVersion(activeProject.id, {
            title: scriptTitle || activeProject.title,
            sections,
            change_summary: 'Lưu phiên bản thủ công từ trình chỉnh sửa',
          })
        : await api.saveScript(activeProject.id, {
            title: scriptTitle || activeProject.title,
            sections,
            change_summary: 'Cập nhật bản nháp hiện tại',
            create_new_version: false,
          });
      syncFromScript(updated, activeProject.title);
      const detail = await api.getProject(activeProject.id);
      setActiveProject(detail);
      setSuccessMsg(
        asNewVersion
          ? `Đã lưu phiên bản mới v${updated.current_version?.version_no ?? ''}.`
          : 'Đã lưu chỉnh sửa kịch bản vào cơ sở dữ liệu.',
      );
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể lưu kịch bản.',
      });
    } finally {
      setSavingScript(false);
    }
  };

  const handleRewriteSection = async (
    sectionId: string,
    action: 'REWRITE' | 'REGENERATE_HOOK' | 'REGENERATE_ENDING' | 'SHORTEN' | 'EXPAND',
  ) => {
    if (!activeProject) return;
    setRewritingSectionId(sectionId);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      // Save unsaved manual edits before invoking AI rewrite
      await api.saveScript(activeProject.id, {
        title: scriptTitle || activeProject.title,
        sections,
        create_new_version: false,
      });
      const res = await api.rewriteScriptSection(activeProject.id, {
        section_id: sectionId,
        action,
        instruction: customPrompt.trim() || undefined,
      });
      syncFromScript(res.script, activeProject.title);
      setSuccessMsg(`AI đã biên tập phân đoạn (${res.change_note}) → phiên bản v${res.script.current_version?.version_no ?? ''}.`);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorBanner({ code: err.code, message: err.message, detail: err.detail });
      } else {
        setErrorBanner({
          message: err instanceof Error ? err.message : 'Không thể biên tập phân đoạn bằng AI.',
        });
      }
    } finally {
      setRewritingSectionId(null);
    }
  };

  const handleApproveScript = async () => {
    if (!activeProject) return;
    setApproving(true);
    setErrorBanner(null);
    setSuccessMsg(null);
    try {
      await api.saveScript(activeProject.id, {
        title: scriptTitle || activeProject.title,
        sections,
        create_new_version: false,
      });
      const res = await api.approveScript(activeProject.id, 'Người dùng duyệt kịch bản trên Studio kiến thức.');
      syncFromScript(res.script, activeProject.title);
      const detail = await api.getProject(activeProject.id);
      setActiveProject(detail);
      const list = await api.listProjects({ project_type: 'KNOWLEDGE' });
      setProjects(list);
      setSuccessMsg('Kịch bản đã được duyệt (SCRIPT_APPROVED) và lưu lịch sử phê duyệt.');
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể duyệt kịch bản.',
      });
    } finally {
      setApproving(false);
    }
  };

  const handleAddSource = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProject || !srcTitle.trim()) return;
    setAddingSource(true);
    setErrorBanner(null);
    try {
      await api.addResearchSource(activeProject.id, {
        title: srcTitle.trim(),
        source_type: srcType,
        url: srcUrl.trim() || undefined,
        excerpt: srcExcerpt.trim() || undefined,
        verification_status: 'VERIFIED',
      });
      setSrcTitle('');
      setSrcUrl('');
      setSrcExcerpt('');
      setShowAddSource(false);
      const detail = await api.getProject(activeProject.id);
      setActiveProject(detail);
    } catch (err) {
      setErrorBanner({
        message: err instanceof Error ? err.message : 'Không thể thêm tài liệu nguồn.',
      });
    } finally {
      setAddingSource(false);
    }
  };

  const handleDeleteSource = async (sourceId: string) => {
    if (!activeProject) return;
    await api.deleteResearchSource(activeProject.id, sourceId);
    const detail = await api.getProject(activeProject.id);
    setActiveProject(detail);
  };

  const addManualSection = () => {
    const nextIdx = sections.length + 1;
    setSections((prev) => [
      ...prev,
      {
        section_id: `sec-${String(nextIdx).padStart(2, '0')}-${Date.now().toString(36)}`,
        label: `PHÂN ĐOẠN ${String(nextIdx).padStart(2, '0')}`,
        section_type: 'CORE',
        time_range: '00:00 – 00:45',
        narration_text: '',
        visual_suggestion: '',
      },
    ]);
  };

  const updateSection = (idx: number, patch: Partial<ScriptSection>) => {
    setSections((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const removeSection = (idx: number) => {
    setSections((prev) => prev.filter((_, i) => i !== idx));
  };

  const loadVersionIntoEditor = (ver: ScriptVersion) => {
    setSections(ver.structured_sections_json);
    setScriptTitle(ver.title);
    setSuccessMsg(`Đang xem nội dung phiên bản v${ver.version_no}. Bấm "Lưu phiên bản mới" nếu muốn khôi phục làm bản hiện tại.`);
  };

  const totalWords = useMemo(
    () => sections.reduce((acc, s) => acc + countWords(s.narration_text), 0),
    [sections],
  );
  const estimatedSpeechSec = Math.round((totalWords / 150) * 60);

  const currentBrief = scriptData?.current_version?.content_brief_json;
  const warnings = scriptData?.current_version?.fact_check_warnings_json ?? [];
  const leftCompareVer = scriptData?.versions.find((v) => v.id === compareLeftId);
  const rightCompareVer = scriptData?.versions.find((v) => v.id === compareRightId);

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left / Center Primary Knowledge Workspace (8 cols) */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        {/* Page Header matching Stitch */}
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Studio kiến thức</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Nhập chủ đề, tổng hợp nguồn tham khảo, gọi Gemini API tạo kịch bản có cấu trúc, biên tập theo phiên bản và phê duyệt.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-lg transition-colors"
            >
              <Icon name="add" className="text-[18px]" />
              <span>Dự án mới</span>
            </button>
            <button
              type="button"
              disabled={!activeProject || generating}
              onClick={handleGenerateScript}
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 disabled:opacity-50 font-label text-label-lg transition-opacity"
            >
              <Icon
                name={generating ? 'progress_activity' : 'auto_awesome'}
                className={`text-[18px] ${generating ? 'animate-spin' : ''}`}
              />
              <span>{generating ? 'Gemini đang viết...' : 'Tạo nội dung AI'}</span>
            </button>
          </div>
        </section>

        {/* Feedback Banners */}
        {errorBanner && (
          <ErrorBanner
            title={
              errorBanner.code === 'PROVIDER_NOT_CONFIGURED'
                ? 'Chưa cấu hình GEMINI_API_KEY'
                : 'Lỗi tạo hoặc lưu kịch bản'
            }
            message={errorBanner.message}
            detail={errorBanner.detail}
            onRetry={activeProject && errorBanner.code !== 'PROVIDER_NOT_CONFIGURED' ? handleGenerateScript : undefined}
            action={
              errorBanner.code === 'PROVIDER_NOT_CONFIGURED' ? (
                <Link
                  to="/ai-providers"
                  className="px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Mở Nhà cung cấp AI
                </Link>
              ) : undefined
            }
          />
        )}

        {successMsg && (
          <div className="p-3.5 rounded-md bg-success-container/70 border border-success/40 flex flex-wrap items-center justify-between gap-2 text-on-success-container">
            <div className="flex items-center gap-2">
              <Icon name="check_circle" className="text-success text-[18px]" />
              <span className="font-body text-body-md">{successMsg}</span>
            </div>
            {lastUsageNote && (
              <span className="font-mono text-mono-xs text-on-success-container/90">{lastUsageNote}</span>
            )}
          </div>
        )}

        {/* Create Project Modal / Inline Drawer */}
        {showCreateModal && (
          <Panel className="p-gutter-xl border-primary/70 flex flex-col gap-4">
            <header className="flex items-center justify-between">
              <h2 className="font-headline text-headline-md text-on-surface">Tạo dự án kiến thức mới</h2>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-on-surface-muted hover:text-on-surface"
              >
                <Icon name="close" />
              </button>
            </header>
            <form onSubmit={handleCreateProject} className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <label className="md:col-span-2 flex flex-col gap-1">
                <span className="font-label text-label-md text-on-surface-muted">Tên dự án *</span>
                <input
                  type="text"
                  required
                  value={newProjectTitle}
                  onChange={(e) => setNewProjectTitle(e.target.value)}
                  placeholder="Ví dụ: Chip Lượng Tử Hoạt Động Thế Nào?"
                  className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
                />
              </label>
              <label className="md:col-span-2 flex flex-col gap-1">
                <span className="font-label text-label-md text-on-surface-muted">Chủ đề / Ý tưởng cốt lõi</span>
                <textarea
                  rows={2}
                  value={newProjectTopic}
                  onChange={(e) => setNewProjectTopic(e.target.value)}
                  placeholder="Giải thích nguyên lý qubit, sự chồng chập lượng tử và ứng dụng thực tế bằng ví dụ dễ hiểu..."
                  className="p-3 rounded bg-background border border-border text-on-surface font-body text-body-md focus:outline-none focus:border-primary"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-label text-label-md text-on-surface-muted">Nền tảng mục tiêu</span>
                <select
                  value={newProjectPlatform}
                  onChange={(e) => setNewProjectPlatform(e.target.value as PlatformType)}
                  className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
                >
                  <option value="YOUTUBE">YouTube (16:9)</option>
                  <option value="TIKTOK">TikTok (9:16)</option>
                  <option value="SHORTS">YouTube Shorts (9:16)</option>
                  <option value="FACEBOOK_REELS">Facebook Reels (9:16)</option>
                  <option value="PODCAST">Podcast / Video dài</option>
                </select>
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-label text-label-md text-on-surface-muted">Chế độ nội dung</span>
                <select
                  value={newProjectMode}
                  onChange={(e) => setNewProjectMode(e.target.value as ContentMode)}
                  className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
                >
                  <option value="KNOWLEDGE_BASED">Chia sẻ kiến thức (Knowledge-based)</option>
                  <option value="PERSONAL_EXPERIENCE">Chia sẻ kinh nghiệm cá nhân</option>
                  <option value="CREATIVE_STORYTELLING">Kể chuyện sáng tạo</option>
                </select>
              </label>

              <div className="md:col-span-2 flex flex-col gap-2">
                <span className="font-label text-label-sm uppercase text-on-surface-muted">
                  Chế độ âm thanh (Audio Mode)
                </span>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                  {(
                    [
                      ['MUSIC_VIDEO', 'Video ca nhạc', 'Giọng hát + AI sáng tác lời + nhịp beat & karaoke', 'music_note'],
                      ['NARRATION', 'Video thuyết minh', 'Giọng đọc tiếng Việt (TTS) + nhạc nền ducking', 'record_voice_over'],
                      ['HYBRID', 'Video kết hợp', 'Kết hợp giọng hát, giọng đọc, hội thoại & nhiều track', 'tune'],
                    ] as const
                  ).map(([modeId, label, desc, icon]) => {
                    const active = newProjectAudioMode === modeId;
                    return (
                      <button
                        key={modeId}
                        type="button"
                        onClick={() => setNewProjectAudioMode(modeId)}
                        className={`text-left p-3 rounded border transition-colors flex flex-col gap-1 ${
                          active
                            ? 'bg-primary/15 border-primary text-on-surface'
                            : 'bg-background border-border text-on-surface-muted hover:border-primary/50'
                        }`}
                      >
                        <div className="flex items-center gap-1.5">
                          <Icon name={icon} className={`text-[18px] ${active ? 'text-primary' : 'text-on-surface-muted'}`} />
                          <span className="font-label text-label-md text-on-surface">{label}</span>
                        </div>
                        <span className="font-body text-body-xs text-on-surface-muted">{desc}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="md:col-span-2 flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded bg-elevated border border-border font-label text-label-md text-on-surface-muted"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
                >
                  {creating ? 'Đang tạo...' : 'Tạo dự án'}
                </button>
              </div>
            </form>
          </Panel>
        )}

        {loadingList || loadingProject ? (
          <LoadingCard label="Đang tải không gian Studio kiến thức..." />
        ) : !activeProject ? (
          <EmptyState
            icon="menu_book"
            title="Bắt đầu dự án chia sẻ kiến thức đầu tiên"
            description="Tạo một dự án kiến thức, nhập chủ đề và cấu hình đối tượng/giọng điệu để Gemini API tạo Content Brief, dàn ý và kịch bản từng phân đoạn."
            action={
              <button
                type="button"
                onClick={() => setShowCreateModal(true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                <Icon name="add" className="text-[18px]" />
                <span>Tạo dự án kiến thức mới</span>
              </button>
            }
          />
        ) : (
          <>
            {/* Active Knowledge Project Card & Full Configuration */}
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="flex flex-col gap-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-headline text-headline-md text-on-panel truncate">
                      {activeProject.title}
                    </h2>
                    <Badge tone={(PROJECT_STATUS_LABELS[activeProject.status] ?? { tone: 'neutral' }).tone}>
                      {(PROJECT_STATUS_LABELS[activeProject.status] ?? { label: activeProject.status }).label}
                    </Badge>
                    <Badge tone={activeProject.audio_mode === 'MUSIC_VIDEO' ? 'primary' : activeProject.audio_mode === 'HYBRID' ? 'secondary' : 'neutral'}>
                      {activeProject.audio_mode === 'MUSIC_VIDEO'
                        ? 'Video ca nhạc'
                        : activeProject.audio_mode === 'HYBRID'
                          ? 'Âm thanh kết hợp'
                          : 'Video thuyết minh'}
                    </Badge>
                    {scriptData?.current_version && (
                      <Badge tone="neutral" mono>
                        v{scriptData.current_version.version_no}
                      </Badge>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 font-mono text-mono-xs text-on-surface-muted">
                    <span>{form.category}</span>
                    <span>·</span>
                    <span className="tabular-nums">
                      {formatNumber(totalWords)} từ · ~{formatDuration(estimatedSpeechSec)}
                    </span>
                    <span>·</span>
                    <span className="text-secondary">
                      {PLATFORM_LABELS[form.platform] ?? form.platform} {form.aspect_ratio}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => setShowBriefConfig((v) => !v)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
                  >
                    <Icon name="tune" className="text-[16px]" />
                    <span>{showBriefConfig ? 'Thu gọn cấu hình' : 'Cấu hình chủ đề'}</span>
                  </button>
                  <button
                    type="button"
                    disabled={approving || sections.length === 0}
                    onClick={handleApproveScript}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-success-container text-on-success-container border border-success/40 hover:opacity-90 disabled:opacity-40 font-label text-label-md"
                  >
                    <Icon name="check_circle" className="text-[16px]" />
                    <span>{approving ? 'Đang duyệt...' : 'Duyệt kịch bản'}</span>
                  </button>
                </div>
              </div>

              {/* Content Mode Tabs matching Stitch */}
              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-border">
                {(Object.keys(CONTENT_MODE_LABELS) as ContentMode[]).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setForm({ ...form, content_mode: mode })}
                    className={`px-3 py-1.5 rounded font-label text-label-md border transition-colors ${
                      form.content_mode === mode
                        ? 'bg-elevated text-on-elevated border-primary'
                        : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                    }`}
                  >
                    {CONTENT_MODE_LABELS[mode]}
                  </button>
                ))}
              </div>

              {/* Prompt Input Row matching Stitch */}
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
                <input
                  type="text"
                  value={customPrompt}
                  onChange={(e) => setCustomPrompt(e.target.value)}
                  placeholder="Yêu cầu bổ sung cho Gemini (ví dụ: mở đầu bằng câu hỏi phản trực giác)..."
                  aria-label="Yêu cầu viết kịch bản AI"
                  className="flex-1 h-10 px-3 rounded bg-background border border-border font-body text-body-md text-on-surface placeholder:text-on-surface-muted focus:outline-none focus:border-primary"
                />
                <button
                  type="button"
                  disabled={generating}
                  onClick={handleGenerateScript}
                  className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md shrink-0"
                >
                  <Icon name="refresh" className="text-primary text-[18px]" />
                  <span>{generating ? 'Đang tạo...' : 'Tạo / Viết lại theo Prompt'}</span>
                </button>
              </div>

              {/* Detailed Brief Configuration Grid */}
              {showBriefConfig && (
                <div className="pt-4 border-t border-border grid grid-cols-1 md:grid-cols-2 gap-3">
                  <label className="md:col-span-2 flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Chủ đề chi tiết *</span>
                    <textarea
                      rows={2}
                      value={form.topic}
                      onChange={(e) => setForm({ ...form, topic: e.target.value })}
                      className="p-2.5 rounded bg-background border border-border font-body text-body-md text-on-surface focus:outline-none focus:border-primary"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Tiêu đề dự án</span>
                    <input
                      type="text"
                      value={form.title}
                      onChange={(e) => setForm({ ...form, title: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Danh mục</span>
                    <input
                      type="text"
                      value={form.category}
                      onChange={(e) => setForm({ ...form, category: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Đối tượng khán giả</span>
                    <input
                      type="text"
                      value={form.target_audience}
                      onChange={(e) => setForm({ ...form, target_audience: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Nền tảng</span>
                      <select
                        value={form.platform}
                        onChange={(e) => setForm({ ...form, platform: e.target.value as PlatformType })}
                        className="h-9 px-2 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                      >
                        <option value="YOUTUBE">YouTube</option>
                        <option value="TIKTOK">TikTok</option>
                        <option value="SHORTS">Shorts</option>
                        <option value="FACEBOOK_REELS">Reels</option>
                        <option value="PODCAST">Podcast</option>
                      </select>
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Khung hình</span>
                      <select
                        value={form.aspect_ratio}
                        onChange={(e) => setForm({ ...form, aspect_ratio: e.target.value })}
                        className="h-9 px-2 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
                      >
                        <option value="16:9">16:9</option>
                        <option value="9:16">9:16</option>
                        <option value="1:1">1:1</option>
                      </select>
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-muted">Thời lượng (s)</span>
                      <input
                        type="number"
                        min={15}
                        max={3600}
                        value={form.target_duration_sec}
                        onChange={(e) =>
                          setForm({ ...form, target_duration_sec: Number(e.target.value) || 60 })
                        }
                        className="h-9 px-2 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
                      />
                    </label>
                  </div>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Giọng điệu (Tone)</span>
                    <input
                      type="text"
                      value={form.tone}
                      onChange={(e) => setForm({ ...form, tone: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Phong cách lời dẫn</span>
                    <input
                      type="text"
                      value={form.narration_style}
                      onChange={(e) => setForm({ ...form, narration_style: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Phong cách hình ảnh</span>
                    <input
                      type="text"
                      value={form.visual_style}
                      onChange={(e) => setForm({ ...form, visual_style: e.target.value })}
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm text-on-surface-muted">Hướng dẫn bổ sung</span>
                    <input
                      type="text"
                      value={form.additional_instructions}
                      onChange={(e) => setForm({ ...form, additional_instructions: e.target.value })}
                      placeholder="Ràng buộc thuật ngữ, ví dụ mong muốn..."
                      className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
                    />
                  </label>
                  <div className="md:col-span-2 flex justify-end pt-1">
                    <button
                      type="button"
                      disabled={savingBrief}
                      onClick={handleSaveBrief}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
                    >
                      <Icon name="save" className="text-[16px]" />
                      <span>{savingBrief ? 'Đang lưu...' : 'Lưu cấu hình dự án'}</span>
                    </button>
                  </div>
                </div>
              )}
            </Panel>

            {/* Content Brief + Outline + Fact-Check Warnings */}
            {currentBrief && (currentBrief.summary || currentBrief.main_message || warnings.length > 0) && (
              <Panel className="p-gutter-xl flex flex-col gap-4">
                <header className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Icon name="summarize" className="text-secondary text-[20px]" />
                    <h2 className="font-headline text-title-lg text-on-panel">
                      Content Brief, Dàn ý &amp; Cảnh báo kiểm chứng
                    </h2>
                  </div>
                  <Badge tone="secondary">Có cấu trúc</Badge>
                </header>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {currentBrief.main_message && (
                    <div className="p-3.5 rounded bg-elevated/60 border border-border flex flex-col gap-1">
                      <span className="font-label text-label-sm uppercase text-secondary">Thông điệp cốt lõi</span>
                      <p className="font-body text-body-md text-on-surface">{currentBrief.main_message}</p>
                    </div>
                  )}
                  {currentBrief.summary && (
                    <div className="p-3.5 rounded bg-elevated/60 border border-border flex flex-col gap-1">
                      <span className="font-label text-label-sm uppercase text-primary">Tóm tắt định hướng</span>
                      <p className="font-body text-body-md text-on-surface">{currentBrief.summary}</p>
                    </div>
                  )}
                </div>

                {currentBrief.outline && currentBrief.outline.length > 0 && (
                  <div className="flex flex-col gap-1.5">
                    <span className="font-label text-label-sm uppercase text-on-surface-muted">Dàn ý đề xuất</span>
                    <ol className="list-decimal list-inside grid grid-cols-1 md:grid-cols-2 gap-1.5 font-body text-body-sm text-on-surface">
                      {currentBrief.outline.map((item, idx) => (
                        <li key={idx} className="bg-background px-3 py-2 rounded border border-border">
                          {item}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}

                {currentBrief.grounding_limitation_note && (
                  <div className="p-3 rounded bg-background border border-border flex items-start gap-2 text-on-surface-muted font-body text-body-sm">
                    <Icon name="info" className="text-secondary text-[16px] mt-0.5 shrink-0" />
                    <span>{currentBrief.grounding_limitation_note}</span>
                  </div>
                )}

                {warnings.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <span className="font-label text-label-sm uppercase text-warning">
                      Điểm cần kiểm chứng thông tin ({warnings.length})
                    </span>
                    {warnings.map((w, i) => (
                      <div
                        key={i}
                        className="p-3 rounded bg-[#241D0F] border border-warning/40 flex flex-col gap-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-label text-label-md text-[#F6C86E]">{w.claim}</span>
                          <Badge tone="warning">{w.verification_status}</Badge>
                        </div>
                        <p className="font-body text-body-sm text-on-surface-muted">{w.reason}</p>
                        <p className="font-body text-body-sm text-on-surface">
                          Gợi ý kiểm tra: {w.suggested_check}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            )}

            {/* Script Editor Section matching Stitch */}
            <Panel className="flex flex-col">
              <header className="px-gutter-xl py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Icon name="edit_note" className="text-primary text-[20px]" />
                  <h2 className="font-headline text-title-lg text-on-panel">Trình chỉnh sửa kịch bản</h2>
                  <Badge tone="neutral" mono>
                    {sections.length} phân đoạn
                  </Badge>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {(scriptData?.versions.length ?? 0) >= 2 && (
                    <button
                      type="button"
                      onClick={() => setShowCompare((v) => !v)}
                      className={`inline-flex items-center gap-1 px-3 py-1.5 rounded border font-label text-label-md ${
                        showCompare
                          ? 'bg-primary-container text-on-primary-container border-primary'
                          : 'bg-elevated text-on-elevated border-border hover:border-primary'
                      }`}
                    >
                      <Icon name="compare" className="text-[16px]" />
                      <span>So sánh phiên bản</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={addManualSection}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-md"
                  >
                    <Icon name="add" className="text-[16px]" />
                    <span>Thêm đoạn</span>
                  </button>
                  <button
                    type="button"
                    disabled={savingScript}
                    onClick={() => handleSaveScript(false)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md"
                  >
                    <Icon name="save" className="text-[16px]" />
                    <span>Lưu nháp</span>
                  </button>
                  <button
                    type="button"
                    disabled={savingScript}
                    onClick={() => handleSaveScript(true)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 hover:opacity-90 font-label text-label-md"
                  >
                    <Icon name="history" className="text-[16px]" />
                    <span>Lưu phiên bản mới</span>
                  </button>
                  {activeProject && sections.length > 0 && (
                    <Link
                      to={`/storyboard-studio?projectId=${activeProject.id}`}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-md"
                    >
                      <Icon name="view_carousel" className="text-[16px]" />
                      <span>Sang Phân cảnh</span>
                    </Link>
                  )}
                </div>
              </header>

              {/* Version Compare Panel */}
              {showCompare && scriptData && scriptData.versions.length >= 2 && (
                <div className="p-gutter-xl border-b border-border bg-background/60 flex flex-col gap-3">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <select
                      value={compareLeftId}
                      onChange={(e) => setCompareLeftId(e.target.value)}
                      className="h-9 px-3 rounded bg-panel border border-border font-mono text-mono-xs text-on-surface"
                    >
                      {scriptData.versions.map((v) => (
                        <option key={v.id} value={v.id}>
                          Phiên bản v{v.version_no} — {v.change_summary || formatDateTimeVN(v.created_at)}
                        </option>
                      ))}
                    </select>
                    <select
                      value={compareRightId}
                      onChange={(e) => setCompareRightId(e.target.value)}
                      className="h-9 px-3 rounded bg-panel border border-border font-mono text-mono-xs text-on-surface"
                    >
                      {scriptData.versions.map((v) => (
                        <option key={v.id} value={v.id}>
                          Phiên bản v{v.version_no} — {v.change_summary || formatDateTimeVN(v.created_at)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <pre className="p-3 rounded bg-panel border border-border font-body text-body-sm text-on-surface whitespace-pre-wrap max-h-80 overflow-y-auto">
                      {leftCompareVer?.full_text || 'Không có nội dung.'}
                    </pre>
                    <pre className="p-3 rounded bg-panel border border-secondary/50 font-body text-body-sm text-on-surface whitespace-pre-wrap max-h-80 overflow-y-auto">
                      {rightCompareVer?.full_text || 'Không có nội dung.'}
                    </pre>
                  </div>
                </div>
              )}

              {/* Sections List */}
              {sections.length === 0 ? (
                <div className="p-8 text-center flex flex-col items-center gap-3">
                  <Icon name="description" className="text-on-surface-muted text-[28px]" />
                  <p className="font-body text-body-md text-on-surface-muted max-w-md">
                    Chưa có phân đoạn kịch bản nào. Bấm <strong>Tạo nội dung AI</strong> để Gemini viết kịch bản có cấu trúc, hoặc bấm <strong>Thêm đoạn</strong> để tự biên soạn.
                  </p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {sections.map((sec, idx) => {
                    const isHook = idx === 0 || sec.section_type === 'HOOK';
                    const isCta = idx === sections.length - 1 || sec.section_type === 'CTA';
                    const isBusy = rewritingSectionId === sec.section_id;
                    return (
                      <article
                        key={sec.section_id}
                        className="p-gutter-xl flex flex-col gap-3 hover:bg-elevated/25 transition-colors"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={`font-mono text-mono-xs px-2.5 py-0.5 rounded border ${
                                isHook
                                  ? 'text-primary bg-primary-container/60 border-primary/40'
                                  : isCta
                                    ? 'text-on-success-container bg-success-container/60 border-success/40'
                                    : 'text-secondary bg-secondary-container/60 border-secondary/40'
                              }`}
                            >
                              {String(idx + 1).padStart(2, '0')}
                            </span>
                            <input
                              type="text"
                              value={sec.label}
                              onChange={(e) => updateSection(idx, { label: e.target.value })}
                              aria-label="Nhãn phân đoạn"
                              className="h-7 px-2 rounded bg-background border border-border font-mono text-mono-xs text-on-surface w-56"
                            />
                            <input
                              type="text"
                              value={sec.time_range}
                              onChange={(e) => updateSection(idx, { time_range: e.target.value })}
                              aria-label="Mốc thời gian"
                              className="h-7 px-2 rounded bg-background border border-border font-mono text-mono-xs text-on-surface-muted w-32 tabular-nums"
                            />
                          </div>

                          <div className="flex items-center gap-2">
                            <span className="font-body text-body-sm text-on-surface-muted tabular-nums">
                              {countWords(sec.narration_text)} từ
                            </span>
                            <button
                              type="button"
                              onClick={() => removeSection(idx)}
                              title="Xóa phân đoạn"
                              className="text-on-surface-muted hover:text-error"
                            >
                              <Icon name="delete" className="text-[16px]" />
                            </button>
                          </div>
                        </div>

                        <textarea
                          rows={4}
                          value={sec.narration_text}
                          onChange={(e) => updateSection(idx, { narration_text: e.target.value })}
                          placeholder="Nhập hoặc biên tập lời dẫn voiceover cho phân đoạn này..."
                          className="w-full p-3 rounded bg-background border border-border font-body text-body-md text-on-panel focus:outline-none focus:border-primary leading-relaxed"
                        />

                        <div className="flex items-center gap-2 px-3 py-2 rounded bg-background border border-border">
                          <Icon name="videocam" className="text-secondary text-[16px] shrink-0" />
                          <input
                            type="text"
                            value={sec.visual_suggestion}
                            onChange={(e) => updateSection(idx, { visual_suggestion: e.target.value })}
                            placeholder="Gợi ý hình ảnh / B-roll minh họa..."
                            className="flex-1 bg-transparent font-body text-body-sm text-on-surface-muted focus:text-on-surface focus:outline-none"
                          />
                        </div>

                        {/* Targeted AI Section Actions */}
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <button
                            type="button"
                            disabled={Boolean(rewritingSectionId)}
                            onClick={() => handleRewriteSection(sec.section_id, 'REWRITE')}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface disabled:opacity-50"
                          >
                            <Icon name="auto_fix_high" className="text-primary text-[14px]" />
                            <span>{isBusy ? 'Đang biên tập...' : 'Viết lại đoạn'}</span>
                          </button>
                          {isHook && (
                            <button
                              type="button"
                              disabled={Boolean(rewritingSectionId)}
                              onClick={() => handleRewriteSection(sec.section_id, 'REGENERATE_HOOK')}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface disabled:opacity-50"
                            >
                              <span>Đổi Hook mới</span>
                            </button>
                          )}
                          {isCta && (
                            <button
                              type="button"
                              disabled={Boolean(rewritingSectionId)}
                              onClick={() => handleRewriteSection(sec.section_id, 'REGENERATE_ENDING')}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-success font-label text-label-sm text-on-surface disabled:opacity-50"
                            >
                              <span>Đổi Kết &amp; CTA</span>
                            </button>
                          )}
                          <button
                            type="button"
                            disabled={Boolean(rewritingSectionId)}
                            onClick={() => handleRewriteSection(sec.section_id, 'SHORTEN')}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface-muted hover:text-on-surface disabled:opacity-50"
                          >
                            <span>Rút gọn</span>
                          </button>
                          <button
                            type="button"
                            disabled={Boolean(rewritingSectionId)}
                            onClick={() => handleRewriteSection(sec.section_id, 'EXPAND')}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface-muted hover:text-on-surface disabled:opacity-50"
                          >
                            <span>Mở rộng</span>
                          </button>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </Panel>
          </>
        )}
      </div>

      {/* Right Inspector Panel (4 cols) matching Stitch */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        {/* Applied Learned Knowledge Attribution (M4 RAG) */}
        {styleApplications.length > 0 && (
          <Panel className="p-gutter-xl border-primary/50 flex flex-col gap-3">
            <header className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Icon name="auto_fix_high" className="text-primary text-[18px]" />
                <h2 className="font-headline text-title-lg text-on-panel">
                  Kiến thức đã áp dụng
                </h2>
              </div>
              <Badge tone="primary" mono>
                {styleApplications.length} kỹ thuật
              </Badge>
            </header>
            <div className="flex flex-col gap-2">
              {styleApplications.map((app) => (
                <div
                  key={app.id}
                  className="p-2.5 rounded bg-sidebar border border-border flex flex-col gap-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-label text-label-md text-on-surface">
                      {app.technique_name}
                    </span>
                    <Badge tone="secondary">{app.applied_to_section}</Badge>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-muted">{app.how_applied}</p>
                  {app.collection_id && (
                    <Link
                      to={`/knowledge-detail?styleId=${app.collection_id}`}
                      className="font-mono text-[11px] text-primary hover:underline"
                    >
                      Bộ sưu tập: {app.style_name || 'Xem chi tiết'} →
                    </Link>
                  )}
                </div>
              ))}
            </div>
          </Panel>
        )}

        {/* Research Sources Card */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Tài liệu nguồn</h2>
            {activeProject && (
              <button
                type="button"
                onClick={() => setShowAddSource((v) => !v)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
              >
                <Icon name="add" className="text-[15px]" />
                <span>Thêm nguồn</span>
              </button>
            )}
          </header>

          {showAddSource && activeProject && (
            <form onSubmit={handleAddSource} className="p-3 rounded bg-background border border-border flex flex-col gap-2.5">
              <input
                type="text"
                required
                value={srcTitle}
                onChange={(e) => setSrcTitle(e.target.value)}
                placeholder="Tiêu đề tài liệu / ghi chú..."
                className="h-9 px-2.5 rounded bg-panel border border-border font-body text-body-sm text-on-surface"
              />
              <select
                value={srcType}
                onChange={(e) => setSrcType(e.target.value as SourceType)}
                className="h-9 px-2.5 rounded bg-panel border border-border font-body text-body-sm text-on-surface"
              >
                <option value="USER_NOTE">Ghi chú cá nhân</option>
                <option value="USER_LINK">Liên kết tham khảo</option>
                <option value="USER_DOCUMENT">Trích đoạn tài liệu</option>
              </select>
              <input
                type="url"
                value={srcUrl}
                onChange={(e) => setSrcUrl(e.target.value)}
                placeholder="URL (tùy chọn)"
                className="h-9 px-2.5 rounded bg-panel border border-border font-mono text-mono-xs text-on-surface"
              />
              <textarea
                rows={3}
                value={srcExcerpt}
                onChange={(e) => setSrcExcerpt(e.target.value)}
                placeholder="Ý chính hoặc đoạn trích muốn AI tham khảo..."
                className="p-2.5 rounded bg-panel border border-border font-body text-body-sm text-on-surface"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowAddSource(false)}
                  className="px-2.5 py-1 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={addingSource}
                  className="px-3 py-1 rounded bg-primary text-on-primary font-label text-label-sm"
                >
                  {addingSource ? 'Đang lưu...' : 'Lưu nguồn'}
                </button>
              </div>
            </form>
          )}

          {!activeProject || activeProject.sources.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Chưa có tài liệu nguồn nào. Thêm ghi chú, trích đoạn hoặc liên kết thực tế để Gemini ưu tiên bám sát nguồn của bạn và hạn chế suy diễn.
            </p>
          ) : (
            <div className="flex flex-col gap-2.5">
              {activeProject.sources.map((src) => (
                <div
                  key={src.id}
                  className="p-3 rounded bg-elevated border border-border flex items-start justify-between gap-2"
                >
                  <div className="flex items-start gap-2.5 min-w-0">
                    <Icon
                      name={
                        src.source_type === 'USER_LINK'
                          ? 'link'
                          : src.source_type === 'USER_DOCUMENT'
                            ? 'description'
                            : 'sticky_note_2'
                      }
                      className="text-secondary text-[18px] mt-0.5 shrink-0"
                    />
                    <div className="flex flex-col gap-0.5 min-w-0">
                      <span className="font-label text-label-md text-on-elevated break-words">
                        {src.title}
                      </span>
                      {src.excerpt && (
                        <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                          {src.excerpt}
                        </p>
                      )}
                      {src.url && (
                        <a
                          href={src.url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-mono text-[11px] text-secondary truncate hover:underline"
                        >
                          {src.url}
                        </a>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteSource(src.id)}
                    aria-label="Xóa tài liệu nguồn"
                    className="text-on-surface-muted hover:text-error shrink-0"
                  >
                    <Icon name="close" className="text-[16px]" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Panel>

        {/* Version History & Approvals */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Lịch sử phiên bản</h2>
            <Badge tone="neutral" mono>
              {scriptData?.versions.length ?? 0} bản
            </Badge>
          </header>

          {!scriptData || scriptData.versions.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Mỗi lần tạo bằng Gemini hoặc bấm "Lưu phiên bản mới" sẽ tạo một ảnh chụp bất biến để bạn dễ dàng đối chiếu.
            </p>
          ) : (
            <div className="flex flex-col gap-2 max-h-64 overflow-y-auto">
              {scriptData.versions.map((ver) => {
                const isCurrent = ver.id === scriptData.current_version_id;
                return (
                  <button
                    key={ver.id}
                    type="button"
                    onClick={() => loadVersionIntoEditor(ver)}
                    className={`text-left p-3 rounded border transition-colors flex flex-col gap-1 ${
                      isCurrent
                        ? 'bg-elevated border-primary'
                        : 'bg-background border-border hover:border-secondary'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-mono-xs text-on-surface">
                        Phiên bản v{ver.version_no} {isCurrent ? '· Hiện tại' : ''}
                      </span>
                      <span className="font-mono text-[11px] text-on-surface-muted">
                        {ver.word_count} từ
                      </span>
                    </div>
                    <span className="font-body text-body-sm text-on-surface-muted line-clamp-1">
                      {ver.change_summary || 'Không có ghi chú'}
                    </span>
                    <span className="font-mono text-[11px] text-on-surface-muted">
                      {formatDateTimeVN(ver.created_at)}
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          {activeProject && activeProject.approvals.length > 0 && (
            <div className="pt-3 border-t border-border flex flex-col gap-2">
              <span className="font-label text-label-sm uppercase text-success">Lịch sử phê duyệt</span>
              {activeProject.approvals.slice(0, 3).map((ap) => (
                <div key={ap.id} className="p-2.5 rounded bg-success-container/40 border border-success/30 text-body-sm">
                  <div className="flex items-center justify-between font-mono text-[11px] text-on-success-container">
                    <span>{ap.target_type} · {ap.state}</span>
                    <span>{formatDateTimeVN(ap.created_at)}</span>
                  </div>
                  {ap.user_note && <p className="text-on-surface-muted mt-1">{ap.user_note}</p>}
                </div>
              ))}
            </div>
          )}
        </Panel>

        {/* Knowledge Projects Switcher matching Stitch's "Bản nháp kiến thức" */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-panel">Dự án kiến thức</h2>
            <span className="font-mono text-mono-xs text-on-surface-muted">{projects.length} dự án</span>
          </header>

          {projects.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted">Chưa có dự án nào được lưu.</p>
          ) : (
            <div className="flex flex-col gap-2">
              {projects.map((p) => {
                const st = PROJECT_STATUS_LABELS[p.status] ?? { label: p.status, tone: 'neutral' as const };
                const active = p.id === activeProject?.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => loadProjectDetail(p.id)}
                    className={`text-left p-3 rounded border transition-colors flex items-start justify-between gap-2 ${
                      active
                        ? 'bg-elevated border-secondary'
                        : 'bg-background border-border hover:border-border/80 hover:bg-elevated/40'
                    }`}
                  >
                    <div className="flex flex-col gap-0.5 min-w-0">
                      <span className="font-title text-title-md text-on-surface truncate">{p.title}</span>
                      <span className="font-mono text-[11px] text-on-surface-muted">
                        {PLATFORM_LABELS[p.platform] ?? p.platform} · v{p.script_versions_count} · {p.word_count} từ
                      </span>
                    </div>
                    <Badge tone={st.tone}>{st.label}</Badge>
                  </button>
                );
              })}
            </div>
          )}
        </Panel>
      </aside>
    </div>
  );
}
