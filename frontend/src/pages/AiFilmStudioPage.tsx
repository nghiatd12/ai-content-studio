import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import {
  Badge,
  EmptyState,
  ErrorBanner,
  Icon,
  LoadingCard,
  Panel,
} from '../components/ui/Primitives';
import type { FilmWorkspaceData, ProjectListItem } from '../types/api';

const GENRE_TABS = [
  { id: 'SCI_FI', label: 'Khoa học viễn tưởng' },
  { id: 'FANTASY', label: 'Giả tưởng (Fantasy)' },
  { id: 'CINEMA_SHORT', label: 'Phim ngắn điện ảnh' },
  { id: 'ANIMATION_3D', label: 'Hoạt hình 3D' },
];

function formatSec(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function AiFilmStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filmProjects, setFilmProjects] = useState<ProjectListItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [workspace, setWorkspace] = useState<FilmWorkspaceData | null>(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // New film project form
  const [showNewForm, setShowNewForm] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newGenre, setNewGenre] = useState('SCI_FI');
  const [newRatio, setNewRatio] = useState('16:9');
  const [newDuration, setNewDuration] = useState(120);
  const [newLogline, setNewLogline] = useState('');

  // Editable Story Bible fields
  const [genre, setGenre] = useState('SCI_FI');
  const [logline, setLogline] = useState('');
  const [premise, setPremise] = useState('');
  const [theme, setTheme] = useState('');
  const [worldSetting, setWorldSetting] = useState('');
  const [directorNotes, setDirectorNotes] = useState('');
  const [endingNotes, setEndingNotes] = useState('');
  const [targetScenes, setTargetScenes] = useState(5);

  const syncStoryBible = (data: FilmWorkspaceData) => {
    setWorkspace(data);
    setGenre(data.story_bible.genre || 'SCI_FI');
    setLogline(data.story_bible.logline || '');
    setPremise(data.story_bible.premise || '');
    setTheme(data.story_bible.theme || '');
    setWorldSetting(data.story_bible.world_setting || '');
    setDirectorNotes(data.story_bible.director_notes || '');
    setEndingNotes(data.story_bible.ending_notes || '');
  };

  const loadWorkspace = async (pid: string) => {
    setBusy('load');
    setError(null);
    try {
      const data = await api.getFilmWorkspace(pid);
      syncStoryBible(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải dự án phim AI.');
    } finally {
      setBusy(null);
    }
  };

  const loadFilms = async (preferredId?: string | null) => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listProjects({ project_type: 'AI_FILM' });
      setFilmProjects(list);
      const paramPid = preferredId ?? searchParams.get('projectId');
      const pid = (paramPid && list.some((p) => p.id === paramPid) ? paramPid : list[0]?.id) ?? '';
      setSelectedProjectId(pid);
      if (pid) {
        await loadWorkspace(pid);
      } else {
        setWorkspace(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách dự án phim AI.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadFilms();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCreateFilm = async () => {
    if (!newTitle.trim()) return;
    setBusy('create');
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await api.createFilmProject({
        title: newTitle.trim(),
        genre: newGenre,
        aspect_ratio: newRatio,
        target_duration_sec: newDuration,
        logline: newLogline.trim(),
      });
      setNewTitle('');
      setNewLogline('');
      setShowNewForm(false);
      setSearchParams({ projectId: created.project_id });
      await loadFilms(created.project_id);
      setSuccessMsg(`Đã tạo dự án phim "${created.project_title}".`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo dự án phim mới.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveStoryBible = async () => {
    if (!selectedProjectId) return;
    setBusy('save');
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await api.updateFilmStoryBible(selectedProjectId, {
        genre,
        logline,
        premise,
        theme,
        world_setting: worldSetting,
        director_notes: directorNotes,
        ending_notes: endingNotes,
      });
      syncStoryBible(updated);
      setSuccessMsg('Đã lưu Story Bible vào cơ sở dữ liệu.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu Story Bible.');
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateScreenplay = async () => {
    if (!selectedProjectId) return;
    setBusy('generate');
    setError(null);
    setSuccessMsg(null);
    try {
      await api.updateFilmStoryBible(selectedProjectId, {
        genre,
        logline,
        premise,
        theme,
        world_setting: worldSetting,
        director_notes: directorNotes,
        ending_notes: endingNotes,
      });
      const updated = await api.generateFilmScreenplay(selectedProjectId, {
        target_scenes: targetScenes,
        director_prompt: directorNotes || logline,
      });
      syncStoryBible(updated);
      setSuccessMsg(
        `Đã tạo Story Bible, ${updated.characters.length} nhân vật, ${updated.locations.length} bối cảnh và ${updated.scenes.length} phân cảnh điện ảnh!`,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo kịch bản phim bằng Gemini.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveStory = async () => {
    if (!selectedProjectId) return;
    setBusy('approve');
    setError(null);
    try {
      const updated = await api.approveFilmStoryBible(selectedProjectId);
      syncStoryBible(updated);
      setSuccessMsg('Đã phê duyệt Story Bible & kịch bản phim.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể duyệt Story Bible.');
    } finally {
      setBusy(null);
    }
  };

  const handleContinuityCheck = async () => {
    if (!selectedProjectId) return;
    setBusy('continuity');
    setError(null);
    try {
      const updated = await api.runFilmContinuityCheck(selectedProjectId);
      syncStoryBible(updated);
      setSuccessMsg(
        `Hoàn tất kiểm tra tính nhất quán: phát hiện ${updated.continuity_issues.filter((i) => !i.resolved).length} cảnh báo cần lưu ý.`,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể chạy kiểm tra nhất quán.');
    } finally {
      setBusy(null);
    }
  };

  const handleToggleIssue = async (issueId: string, resolved: boolean) => {
    if (!selectedProjectId) return;
    try {
      const updated = await api.toggleContinuityIssue(selectedProjectId, issueId, resolved);
      syncStoryBible(updated);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật cảnh báo.');
    }
  };

  if (loading) return <LoadingCard label="Đang tải Studio phim AI..." />;

  const unresolvedIssues = workspace?.continuity_issues.filter((i) => !i.resolved) ?? [];

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left 8 Columns: Film Project, Story Bible, Multi-Scene Screenplay */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Studio phim AI</h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Xây dựng Story Bible, khóa nhân vật &amp; bối cảnh nhất quán, biên kịch đa phân cảnh và kiểm soát continuity.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {filmProjects.length > 0 && (
              <select
                value={selectedProjectId}
                onChange={(e) => {
                  const id = e.target.value;
                  setSelectedProjectId(id);
                  setSearchParams({ projectId: id });
                  void loadWorkspace(id);
                }}
                className="h-9 px-3 rounded bg-panel border border-border text-on-surface font-body text-body-md min-w-[200px]"
              >
                {filmProjects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => setShowNewForm((v) => !v)}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
            >
              <Icon name="movie" className="text-[17px]" />
              <span>Dự án phim mới</span>
            </button>
            {workspace && (
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleGenerateScreenplay}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
              >
                <Icon name="auto_awesome" className="text-[18px]" />
                <span>{busy === 'generate' ? 'Đang biên kịch...' : 'Tạo kịch bản phim (AI)'}</span>
              </button>
            )}
          </div>
        </section>

        {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}
        {successMsg && (
          <div className="p-3 rounded-md bg-success-container border border-success/40 text-on-success-container font-body text-body-md flex items-center gap-2">
            <Icon name="check_circle" className="text-success text-[18px]" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Create New Film Project Form */}
        {showNewForm && (
          <Panel className="p-gutter-xl border-primary/50 flex flex-col gap-3">
            <h2 className="font-headline text-title-lg text-on-surface">Khởi tạo Dự án Phim AI mới</h2>
            <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
              <input
                type="text"
                placeholder="Tên phim ngắn (VD: Quỹ Đạo Neon: Tập 01)"
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                className="md:col-span-6 h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              />
              <select
                value={newGenre}
                onChange={(e) => setNewGenre(e.target.value)}
                className="md:col-span-3 h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                {GENRE_TABS.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.label}
                  </option>
                ))}
              </select>
              <select
                value={newRatio}
                onChange={(e) => setNewRatio(e.target.value)}
                className="md:col-span-3 h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              >
                <option value="16:9">16:9 Ngang</option>
                <option value="9:16">9:16 Dọc</option>
              </select>
              <input
                type="text"
                placeholder="Logline / ý tưởng cốt lõi của bộ phim..."
                value={newLogline}
                onChange={(e) => setNewLogline(e.target.value)}
                className="md:col-span-8 h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              />
              <input
                type="number"
                min={30}
                max={1800}
                value={newDuration}
                onChange={(e) => setNewDuration(Number(e.target.value) || 120)}
                className="md:col-span-2 h-10 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              />
              <button
                type="button"
                disabled={!newTitle.trim() || busy !== null}
                onClick={handleCreateFilm}
                className="md:col-span-2 h-10 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40"
              >
                Tạo phim
              </button>
            </div>
          </Panel>
        )}

        {!workspace ? (
          <EmptyState
            icon="theaters"
            title="Chưa có dự án Phim AI nào"
            description="Tạo dự án phim mới để xây dựng Story Bible, khóa nhân vật (Character Bible), bối cảnh (Location Bible), kịch bản đa phân cảnh và kiểm tra tính nhất quán."
            action={
              <button
                type="button"
                onClick={() => setShowNewForm(true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
              >
                <Icon name="movie" className="text-[18px]" />
                <span>Tạo dự án phim AI đầu tiên</span>
              </button>
            }
          />
        ) : (
          <>
            {/* Active Film Project Header & Story Bible Card */}
            <Panel className="p-gutter-xl flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-headline text-headline-md text-on-panel">
                      {workspace.project_title}
                    </h2>
                    <Badge tone={workspace.story_bible.approval_status === 'APPROVED' ? 'success' : 'primary'}>
                      {workspace.story_bible.approval_status === 'APPROVED'
                        ? 'Đã duyệt Story Bible'
                        : 'Đang phát triển'}
                    </Badge>
                  </div>
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    {workspace.scenes.length} phân cảnh · {workspace.aspect_ratio} · Mục tiêu{' '}
                    {formatSec(workspace.target_duration_sec)} · {workspace.renders_count} bản xuất MP4
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={handleApproveStory}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-success text-on-success font-label text-label-md hover:opacity-90"
                  >
                    <Icon name="check_circle" className="text-[16px]" />
                    <span>Duyệt kịch bản</span>
                  </button>
                  <Link
                    to={`/storyboard-studio?projectId=${workspace.project_id}`}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-md"
                  >
                    <Icon name="view_carousel" className="text-[16px]" />
                    <span>Phân cảnh</span>
                  </Link>
                  <Link
                    to={`/generation-center?projectId=${workspace.project_id}`}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
                  >
                    <Icon name="bolt" className="text-[16px]" />
                    <span>Takes &amp; Render</span>
                  </Link>
                </div>
              </div>

              {/* Genre Tabs */}
              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-border">
                {GENRE_TABS.map((g) => (
                  <button
                    key={g.id}
                    type="button"
                    onClick={() => setGenre(g.id)}
                    className={`px-3 py-1 rounded border font-label text-label-md transition-colors ${
                      genre === g.id
                        ? 'bg-elevated text-on-elevated border-primary'
                        : 'bg-background text-on-surface-muted border-border hover:text-on-surface'
                    }`}
                  >
                    {g.label}
                  </button>
                ))}
              </div>

              {/* Story Bible Fields */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <label className="flex flex-col gap-1 md:col-span-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Logline / Tiền đề cốt truyện (Premise)
                  </span>
                  <input
                    type="text"
                    value={logline}
                    onChange={(e) => setLogline(e.target.value)}
                    placeholder="Tóm tắt 1-2 câu cô đọng về nhân vật chính, xung đột và mục tiêu..."
                    className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
                  />
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Chủ đề tư tưởng (Theme)
                  </span>
                  <input
                    type="text"
                    value={theme}
                    onChange={(e) => setTheme(e.target.value)}
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Số phân cảnh mục tiêu khi AI biên kịch
                  </span>
                  <input
                    type="number"
                    min={2}
                    max={15}
                    value={targetScenes}
                    onChange={(e) => setTargetScenes(Number(e.target.value) || 5)}
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
                  />
                </label>

                <label className="flex flex-col gap-1 md:col-span-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Thế giới &amp; Bối cảnh (World Setting)
                  </span>
                  <textarea
                    rows={2}
                    value={worldSetting}
                    onChange={(e) => setWorldSetting(e.target.value)}
                    className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                </label>

                <label className="flex flex-col gap-1 md:col-span-2">
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Chỉ đạo đạo diễn &amp; Kết thúc (Director Notes / Ending)
                  </span>
                  <textarea
                    rows={2}
                    value={directorNotes}
                    onChange={(e) => setDirectorNotes(e.target.value)}
                    placeholder="Nhịp phim, phong cách ống kính, tông màu chủ đạo..."
                    className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                  />
                </label>
              </div>

              {workspace.story_bible.acts_json.length > 0 && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                  {workspace.story_bible.acts_json.map((act) => (
                    <div
                      key={act.act_no}
                      className="p-3 rounded bg-background border border-border flex flex-col gap-1"
                    >
                      <span className="font-mono text-mono-xs text-secondary">{act.title}</span>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        {act.summary || 'Chưa có tóm tắt hồi.'}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex justify-end">
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleSaveStoryBible}
                  className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
                >
                  <Icon name="save" className="text-[16px]" />
                  <span>{busy === 'save' ? 'Đang lưu...' : 'Lưu Story Bible'}</span>
                </button>
              </div>
            </Panel>

            {/* Multi-Scene Screenplay Breakdown */}
            <Panel className="flex flex-col">
              <header className="px-gutter-xl py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Icon name="movie" className="text-primary text-[20px]" />
                  <h2 className="font-headline text-title-lg text-on-panel">
                    Kịch bản đa phân cảnh (Screenplay)
                  </h2>
                  <Badge tone="neutral" mono>
                    {workspace.scenes.length} cảnh
                  </Badge>
                </div>
                <Link
                  to={`/storyboard-studio?projectId=${workspace.project_id}`}
                  className="font-label text-label-md text-secondary hover:underline"
                >
                  Chỉnh sửa chi tiết tại Studio phân cảnh →
                </Link>
              </header>

              {workspace.scenes.length === 0 ? (
                <div className="p-8 text-center font-body text-body-md text-on-surface-muted">
                  Chưa có phân cảnh nào. Nhấn <strong>Tạo kịch bản phim (AI)</strong> ở góc trên để Gemini xây dựng toàn bộ phân cảnh, nhân vật và bối cảnh.
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {workspace.scenes.map((sc) => (
                    <article
                      key={sc.id}
                      className="p-gutter-xl flex flex-col gap-3 hover:bg-elevated/30 transition-colors"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone="primary" mono>
                            {sc.scene_code} · {sc.title}
                          </Badge>
                          <span className="font-mono text-mono-xs text-on-surface-muted">
                            {formatSec(sc.start_sec)} – {formatSec(sc.end_sec)}
                          </span>
                        </div>
                        <Badge tone={sc.approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                          {sc.approval_status === 'APPROVED' ? 'Đã duyệt' : 'Bản nháp'}
                        </Badge>
                      </div>
                      <p className="font-body text-body-md text-on-panel">
                        {sc.visual_description || 'Chưa có mô tả hành động.'}
                      </p>
                      {sc.narration_text && (
                        <blockquote className="pl-3 border-l-2 border-primary font-body text-body-sm text-on-surface italic">
                          “{sc.narration_text}”
                        </blockquote>
                      )}
                      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded bg-background border border-border">
                        <span className="font-body text-body-sm text-on-surface-muted">
                          {sc.shot_type} · {sc.camera_angle} · {sc.camera_movement}
                          {sc.lighting ? ` · ${sc.lighting}` : ''}
                        </span>
                        <Link
                          to={`/visual-studio?projectId=${workspace.project_id}&sceneId=${sc.id}`}
                          className="font-label text-label-sm text-secondary hover:underline"
                        >
                          Tạo khung hình →
                        </Link>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </Panel>
          </>
        )}
      </div>

      {/* Right 4 Columns: Character Bible, Location Bible & Continuity Warnings */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl xl:sticky xl:top-[72px]">
        {workspace && (
          <>
            {/* Continuity Checker Card */}
            <Panel className="p-gutter-xl flex flex-col gap-3">
              <header className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Icon name="rule" className="text-warning text-[19px]" />
                  <h2 className="font-headline text-title-lg text-on-panel">
                    Tính nhất quán (Continuity)
                  </h2>
                </div>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleContinuityCheck}
                  className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-warning font-label text-label-sm text-on-surface"
                >
                  {busy === 'continuity' ? 'Đang quét...' : 'Quét kiểm tra'}
                </button>
              </header>

              {workspace.continuity_issues.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted">
                  Chưa có cảnh báo nào. Bấm <strong>Quét kiểm tra</strong> để rà soát nhân vật, trang phục, bối cảnh và ánh sáng giữa các cảnh.
                </p>
              ) : (
                <div className="flex flex-col gap-2 max-h-72 overflow-y-auto pr-1">
                  <span className="font-mono text-mono-xs text-on-surface-muted">
                    Còn {unresolvedIssues.length}/{workspace.continuity_issues.length} cảnh báo chưa xử lý
                  </span>
                  {workspace.continuity_issues.map((issue) => (
                    <div
                      key={issue.id}
                      className={`p-3 rounded border flex flex-col gap-1.5 ${
                        issue.resolved
                          ? 'bg-background/60 border-border opacity-60'
                          : 'bg-[#241D0F] border-warning/40'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-label text-label-md text-on-surface">
                          {issue.title}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleToggleIssue(issue.id, !issue.resolved)}
                          className="text-label-sm font-label text-secondary hover:underline shrink-0"
                        >
                          {issue.resolved ? 'Mở lại' : 'Đã xử lý'}
                        </button>
                      </div>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        {issue.description}
                      </p>
                      {issue.suggested_fix && (
                        <p className="font-body text-body-sm text-secondary">
                          Gợi ý: {issue.suggested_fix}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Panel>

            {/* Characters Bible */}
            <Panel className="p-gutter-xl flex flex-col gap-3">
              <header className="flex items-center justify-between">
                <h2 className="font-headline text-title-lg text-on-panel">
                  Nhân vật AI ({workspace.characters.length})
                </h2>
                <Link
                  to={`/storyboard-studio?projectId=${workspace.project_id}`}
                  className="font-label text-label-sm text-secondary hover:underline"
                >
                  Quản lý Bible →
                </Link>
              </header>
              {workspace.characters.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted">
                  Chưa có hồ sơ nhân vật. Hãy chạy Tạo kịch bản phim (AI) hoặc thêm trong Hồ sơ Bible.
                </p>
              ) : (
                <div className="flex flex-col gap-2.5">
                  {workspace.characters.map((ch) => (
                    <div
                      key={ch.id}
                      className="p-3 rounded bg-elevated border border-border flex items-start gap-3"
                    >
                      {ch.reference_image_url ? (
                        <img
                          src={ch.reference_image_url}
                          alt={ch.name}
                          className="w-12 h-12 rounded object-cover border border-border shrink-0"
                        />
                      ) : (
                        <div className="w-12 h-12 rounded bg-background border border-border flex items-center justify-center text-primary shrink-0">
                          <Icon name="person" className="text-[22px]" />
                        </div>
                      )}
                      <div className="min-w-0 flex-1 flex flex-col gap-0.5">
                        <div className="flex items-center gap-1.5">
                          <span className="font-headline text-title-md text-on-surface truncate">
                            {ch.name}
                          </span>
                          {ch.locked && <Badge tone="success">Khóa</Badge>}
                        </div>
                        <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                          {ch.description}
                        </p>
                        {typeof ch.attributes_json?.voice_profile === 'string' && (
                          <span className="font-mono text-mono-xs text-secondary">
                            Giọng: {ch.attributes_json.voice_profile}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Panel>

            {/* Locations Bible */}
            <Panel className="p-gutter-xl flex flex-col gap-3">
              <h2 className="font-headline text-title-lg text-on-panel">
                Bối cảnh ({workspace.locations.length})
              </h2>
              {workspace.locations.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-muted">
                  Chưa có hồ sơ bối cảnh.
                </p>
              ) : (
                <div className="flex flex-col gap-2">
                  {workspace.locations.map((loc) => (
                    <div
                      key={loc.id}
                      className="p-3 rounded bg-elevated border border-border flex flex-col gap-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-headline text-title-md text-on-surface">
                          {loc.name}
                        </span>
                        {loc.locked && <Badge tone="secondary">Khóa</Badge>}
                      </div>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        {loc.description}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          </>
        )}
      </aside>
    </div>
  );
}
