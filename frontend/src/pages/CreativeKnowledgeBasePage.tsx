import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import type {
  CreativeTechniqueItem,
  KnowledgeCategoryOption,
  StyleCollectionListItem,
} from '../types/api';
import { formatDateTimeVN, formatMs } from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

const FALLBACK_CATEGORIES: KnowledgeCategoryOption[] = [
  { slug: 'cinematic-daily-vlog', label: 'Vlog điện ảnh đời thường' },
  { slug: 'ai-film', label: 'Phim AI' },
  { slug: 'documentary', label: 'Phim tài liệu' },
  { slug: 'storytelling', label: 'Kể chuyện' },
  { slug: 'educational-videos', label: 'Video giáo dục' },
  { slug: 'fast-paced-editing', label: 'Dựng nhịp nhanh' },
  { slug: 'minimalist-videos', label: 'Video tối giản' },
  { slug: 'emotional-storytelling', label: 'Kể chuyện cảm xúc' },
  { slug: 'camera-movement', label: 'Chuyển động máy quay' },
  { slug: 'color-grading', label: 'Chỉnh màu' },
  { slug: 'sound-design', label: 'Thiết kế âm thanh' },
];

export function CreativeKnowledgeBasePage() {
  const navigate = useNavigate();
  const [categories, setCategories] = useState<KnowledgeCategoryOption[]>(FALLBACK_CATEGORIES);
  const [viewMode, setViewMode] = useState<'styles' | 'techniques'>('styles');
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('newest');
  const [includeArchived, setIncludeArchived] = useState(false);

  const [styles, setStyles] = useState<StyleCollectionListItem[]>([]);
  const [techniques, setTechniques] = useState<CreativeTechniqueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Create Style Collection Drawer
  const [showCreateStyle, setShowCreateStyle] = useState(false);
  const [styleName, setStyleName] = useState('');
  const [styleCat, setStyleCat] = useState('documentary');
  const [styleSummary, setStyleSummary] = useState('');
  const [styleTags, setStyleTags] = useState('');
  const [savingStyle, setSavingStyle] = useState(false);

  // Create / Edit Technique Drawer
  const [showTechModal, setShowTechModal] = useState(false);
  const [editingTechId, setEditingTechId] = useState<string | null>(null);
  const [techForm, setTechForm] = useState({
    name: '',
    category: 'storytelling',
    explanation: '',
    when_to_use: '',
    do_notes: '',
    dont_notes: '',
    camera_technique: '',
    camera_movement: '',
    lighting: '',
    color_grading: '',
    editing_rhythm: '',
    transition_technique: '',
    storytelling_pattern: '',
    audio_pattern: '',
    prompt_fragment: '',
    tags: '',
    user_notes: '',
    user_rating: 0,
  });
  const [savingTech, setSavingTech] = useState(false);

  // Merge & Split controls
  const [selectedForMerge, setSelectedForMerge] = useState<Set<string>>(new Set());
  const [showMergeBox, setShowMergeBox] = useState(false);
  const [mergeName, setMergeName] = useState('');
  const [splittingTech, setSplittingTech] = useState<CreativeTechniqueItem | null>(null);
  const [splitPart1, setSplitPart1] = useState('');
  const [splitPart2, setSplitPart2] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, sList, tList] = await Promise.all([
        api.listKnowledgeCategories().catch(() => FALLBACK_CATEGORIES),
        api.listStyles({
          category: selectedCategory,
          include_archived: includeArchived,
          sort_by: sortBy,
          q: searchQuery.trim() || undefined,
        }),
        api.listTechniques({
          category: selectedCategory,
          include_archived: includeArchived,
          q: searchQuery.trim() || undefined,
        }),
      ]);
      setCategories(cats.length > 0 ? cats : FALLBACK_CATEGORIES);
      setStyles(sList);
      setTechniques(tList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải Kho kiến thức sáng tạo.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadData();
    }, 180);
    return () => window.clearTimeout(t);
  }, [selectedCategory, sortBy, includeArchived, searchQuery]);

  const handleCreateStyle = async (e: FormEvent) => {
    e.preventDefault();
    if (!styleName.trim()) return;
    setSavingStyle(true);
    setError(null);
    try {
      const created = await api.createStyle({
        name: styleName.trim(),
        category: styleCat,
        summary: styleSummary.trim(),
        tags: styleTags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setShowCreateStyle(false);
      setStyleName('');
      setStyleSummary('');
      setStyleTags('');
      setNotice(`Đã tạo bộ sưu tập phong cách "${created.name}" (đã lập chỉ mục SQLite FTS5).`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tạo bộ sưu tập.');
    } finally {
      setSavingStyle(false);
    }
  };

  const openCreateTech = () => {
    setEditingTechId(null);
    setTechForm({
      name: '',
      category: selectedCategory !== 'all' ? selectedCategory : 'storytelling',
      explanation: '',
      when_to_use: '',
      do_notes: '',
      dont_notes: '',
      camera_technique: '',
      camera_movement: '',
      lighting: '',
      color_grading: '',
      editing_rhythm: '',
      transition_technique: '',
      storytelling_pattern: '',
      audio_pattern: '',
      prompt_fragment: '',
      tags: '',
      user_notes: '',
      user_rating: 0,
    });
    setShowTechModal(true);
  };

  const openEditTech = (t: CreativeTechniqueItem) => {
    setEditingTechId(t.id);
    setTechForm({
      name: t.name,
      category: t.category,
      explanation: t.explanation,
      when_to_use: t.when_to_use,
      do_notes: t.do_notes,
      dont_notes: t.dont_notes,
      camera_technique: t.camera_technique,
      camera_movement: t.camera_movement,
      lighting: t.lighting,
      color_grading: t.color_grading,
      editing_rhythm: t.editing_rhythm,
      transition_technique: t.transition_technique,
      storytelling_pattern: t.storytelling_pattern,
      audio_pattern: t.audio_pattern,
      prompt_fragment: t.prompt_fragment,
      tags: t.tags.join(', '),
      user_notes: t.user_notes,
      user_rating: t.user_rating,
    });
    setShowTechModal(true);
  };

  const handleSaveTech = async (e: FormEvent) => {
    e.preventDefault();
    if (!techForm.name.trim()) return;
    setSavingTech(true);
    setError(null);
    try {
      const payload = {
        ...techForm,
        tags: techForm.tags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
      };
      if (editingTechId) {
        await api.updateTechnique(editingTechId, payload);
        setNotice('Đã cập nhật kỹ thuật sáng tạo và đồng bộ FTS5.');
      } else {
        await api.createTechnique(payload);
        setNotice('Đã thêm kỹ thuật sáng tạo mới vào kho tri thức.');
      }
      setShowTechModal(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu kỹ thuật.');
    } finally {
      setSavingTech(false);
    }
  };

  const handleToggleArchiveTech = async (t: CreativeTechniqueItem) => {
    await api.updateTechnique(t.id, { is_archived: !t.is_archived });
    setNotice(t.is_archived ? 'Đã khôi phục kỹ thuật.' : 'Đã lưu trữ kỹ thuật.');
    await loadData();
  };

  const handleMergeSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (selectedForMerge.size < 2 || !mergeName.trim()) return;
    try {
      await api.mergeTechniques({
        source_technique_ids: Array.from(selectedForMerge),
        merged_name: mergeName.trim(),
        archive_originals: true,
      });
      setSelectedForMerge(new Set());
      setMergeName('');
      setShowMergeBox(false);
      setNotice('Đã gộp các kỹ thuật đã chọn và lưu trữ bản gốc (giữ nguyên nguồn minh chứng).');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể gộp kỹ thuật.');
    }
  };

  const handleSplitSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!splittingTech || !splitPart1.trim() || !splitPart2.trim()) return;
    try {
      await api.splitTechnique(splittingTech.id, {
        parts: [{ name: splitPart1.trim() }, { name: splitPart2.trim() }],
        archive_original: true,
      });
      setSplittingTech(null);
      setSplitPart1('');
      setSplitPart2('');
      setNotice('Đã tách kỹ thuật thành 2 kỹ thuật riêng biệt (giữ nguyên nguồn minh chứng).');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tách kỹ thuật.');
    }
  };

  const toggleMergeCheck = (id: string) => {
    setSelectedForMerge((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <div className="flex flex-col gap-gutter-xl">
      {/* Page Header matching Stitch */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-headline text-headline-lg text-on-surface">
              Kho kiến thức sáng tạo
            </h1>
            <Badge tone="secondary">Tri thức có cấu trúc · SQLite FTS5</Badge>
          </div>
          <p className="font-body text-body-md text-on-surface-muted">
            Thư viện cá nhân lưu trữ phong cách quay dựng, storytelling, màu sắc và mẫu prompt có nguồn minh chứng (truy xuất RAG, không fine-tune model).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={openCreateTech}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-secondary font-label text-label-md"
          >
            <Icon name="add" className="text-[18px]" />
            <span>Thêm kỹ thuật</span>
          </button>
          <button
            type="button"
            onClick={() => setShowCreateStyle(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-elevated text-on-elevated border border-border hover:border-primary font-label text-label-md"
          >
            <Icon name="create_new_folder" className="text-[18px]" />
            <span>Tạo bộ sưu tập</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('/create-from-learned-knowledge')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary hover:opacity-90 font-label text-label-lg"
          >
            <Icon name="auto_awesome" className="text-[18px]" />
            <span>Tạo nội dung từ kiến thức</span>
          </button>
        </div>
      </section>

      {error && <ErrorBanner message={error} onRetry={loadData} />}
      {notice && (
        <div className="p-3.5 rounded-md bg-success-container/70 border border-success/40 flex items-center gap-2 text-on-success-container font-body text-body-md">
          <Icon name="check_circle" className="text-success text-[18px]" />
          <span>{notice}</span>
        </div>
      )}

      {/* Search, View Switch, Sort & 11 Vietnamese Categories */}
      <Panel className="p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative flex-1 min-w-[260px]">
            <Icon
              name="search"
              className="text-on-surface-muted text-[18px] absolute left-3 top-1/2 -translate-y-1/2"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm kiếm toàn văn FTS5 (hỗ trợ tiếng Việt có dấu hoặc không dấu)..."
              aria-label="Tìm kiếm trong kho kiến thức"
              className="w-full h-10 pl-10 pr-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-muted focus:outline-none focus:border-primary"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center bg-sidebar p-1 rounded border border-border">
              <button
                type="button"
                onClick={() => setViewMode('styles')}
                className={`px-3 py-1 rounded font-label text-label-md ${
                  viewMode === 'styles'
                    ? 'bg-elevated text-on-elevated border border-primary/50'
                    : 'text-on-surface-muted hover:text-on-surface'
                }`}
              >
                Bộ sưu tập ({styles.length})
              </button>
              <button
                type="button"
                onClick={() => setViewMode('techniques')}
                className={`px-3 py-1 rounded font-label text-label-md ${
                  viewMode === 'techniques'
                    ? 'bg-elevated text-on-elevated border border-primary/50'
                    : 'text-on-surface-muted hover:text-on-surface'
                }`}
              >
                Kỹ thuật ({techniques.length})
              </button>
            </div>

            <label className="inline-flex items-center gap-2 px-3 h-10 rounded bg-sidebar border border-border cursor-pointer font-label text-label-sm text-on-surface-muted">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(e) => setIncludeArchived(e.target.checked)}
                className="accent-[#8B7CFF]"
              />
              <span>Hiện lưu trữ</span>
            </label>

            {viewMode === 'styles' && (
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                aria-label="Sắp xếp kiến thức"
                className="h-10 px-3 rounded bg-sidebar border border-border font-label text-label-md text-on-surface"
              >
                <option value="newest">Mới nhất</option>
                <option value="most_sources">Nhiều video tham khảo nhất</option>
                <option value="rating">Đánh giá cao nhất</option>
              </select>
            )}
          </div>
        </div>

        {/* 11 Localized Vietnamese Categories */}
        <div className="flex flex-wrap items-center gap-1.5 pt-2.5 border-t border-border">
          <button
            type="button"
            onClick={() => setSelectedCategory('all')}
            className={`px-3 py-1 rounded font-label text-label-sm border transition-colors ${
              selectedCategory === 'all'
                ? 'bg-elevated text-on-elevated border-primary'
                : 'border-transparent text-on-surface-muted hover:bg-elevated hover:text-on-surface'
            }`}
          >
            Tất cả
          </button>
          {categories.map((cat) => (
            <button
              key={cat.slug}
              type="button"
              onClick={() => setSelectedCategory(cat.slug)}
              className={`px-3 py-1 rounded font-label text-label-sm border transition-colors ${
                selectedCategory === cat.slug
                  ? 'bg-elevated text-on-elevated border-primary'
                  : 'border-transparent text-on-surface-muted hover:bg-elevated hover:text-on-surface'
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </Panel>

      {/* Create Style Collection Modal */}
      {showCreateStyle && (
        <Panel className="p-gutter-xl border-primary/70 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-headline-md text-on-surface">
              Tạo Bộ sưu tập phong cách mới
            </h2>
            <button type="button" onClick={() => setShowCreateStyle(false)} className="text-on-surface-muted hover:text-on-surface">
              <Icon name="close" />
            </button>
          </div>
          <form onSubmit={handleCreateStyle} className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tên bộ sưu tập *</span>
              <input
                type="text"
                required
                value={styleName}
                onChange={(e) => setStyleName(e.target.value)}
                placeholder="Ví dụ: Ánh sáng Low-Key & Nhịp cắt Tài liệu"
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Danh mục tiếng Việt</span>
              <select
                value={styleCat}
                onChange={(e) => setStyleCat(e.target.value)}
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              >
                {categories.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="md:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tóm tắt đặc trưng phong cách</span>
              <textarea
                rows={2}
                value={styleSummary}
                onChange={(e) => setStyleSummary(e.target.value)}
                placeholder="Mô tả ngắn gọn khi nào nên dùng bộ sưu tập này..."
                className="p-3 rounded bg-background border border-border text-on-surface font-body text-body-md"
              />
            </label>
            <label className="md:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Thẻ (cách nhau bằng dấu phẩy)</span>
              <input
                type="text"
                value={styleTags}
                onChange={(e) => setStyleTags(e.target.value)}
                placeholder="Rim Light 45°, J-Cut 1s, Teal & Amber"
                className="h-10 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <div className="md:col-span-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCreateStyle(false)}
                className="px-4 py-2 rounded bg-elevated font-label text-label-md text-on-surface-muted"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={savingStyle}
                className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                {savingStyle ? 'Đang lưu...' : 'Tạo bộ sưu tập'}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {/* Create / Edit Technique Modal */}
      {showTechModal && (
        <Panel className="p-gutter-xl border-secondary/70 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-headline-md text-on-surface">
              {editingTechId ? 'Chỉnh sửa Kỹ thuật sáng tạo' : 'Thêm Kỹ thuật sáng tạo mới'}
            </h2>
            <button type="button" onClick={() => setShowTechModal(false)} className="text-on-surface-muted hover:text-on-surface">
              <Icon name="close" />
            </button>
          </div>
          <form onSubmit={handleSaveTech} className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tên kỹ thuật *</span>
              <input
                type="text"
                required
                value={techForm.name}
                onChange={(e) => setTechForm({ ...techForm, name: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Danh mục</span>
              <select
                value={techForm.category}
                onChange={(e) => setTechForm({ ...techForm, category: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              >
                {categories.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="md:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Giải thích cơ chế &amp; quan sát</span>
              <textarea
                rows={2}
                value={techForm.explanation}
                onChange={(e) => setTechForm({ ...techForm, explanation: e.target.value })}
                className="p-2.5 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Nên làm (Do) / Khi nào dùng</span>
              <input
                type="text"
                value={techForm.do_notes}
                onChange={(e) => setTechForm({ ...techForm, do_notes: e.target.value, when_to_use: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Cần tránh (Don&apos;t)</span>
              <input
                type="text"
                value={techForm.dont_notes}
                onChange={(e) => setTechForm({ ...techForm, dont_notes: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Góc máy / Chuyển động camera</span>
              <input
                type="text"
                value={techForm.camera_movement}
                onChange={(e) => setTechForm({ ...techForm, camera_movement: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Nhịp dựng / Chuyển cảnh</span>
              <input
                type="text"
                value={techForm.editing_rhythm}
                onChange={(e) => setTechForm({ ...techForm, editing_rhythm: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Ánh sáng / Chỉnh màu</span>
              <input
                type="text"
                value={techForm.lighting}
                onChange={(e) => setTechForm({ ...techForm, lighting: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Âm thanh / Storytelling</span>
              <input
                type="text"
                value={techForm.storytelling_pattern}
                onChange={(e) => setTechForm({ ...techForm, storytelling_pattern: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="md:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Mẫu Prompt tái sử dụng (Prompt Fragment)</span>
              <textarea
                rows={2}
                value={techForm.prompt_fragment}
                onChange={(e) => setTechForm({ ...techForm, prompt_fragment: e.target.value })}
                className="p-2.5 rounded bg-background border border-border text-on-surface font-mono text-mono-xs"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Thẻ (cách nhau dấu phẩy)</span>
              <input
                type="text"
                value={techForm.tags}
                onChange={(e) => setTechForm({ ...techForm, tags: e.target.value })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Đánh giá cá nhân (0–5)</span>
              <input
                type="number"
                min={0}
                max={5}
                value={techForm.user_rating}
                onChange={(e) => setTechForm({ ...techForm, user_rating: Number(e.target.value) || 0 })}
                className="h-9 px-3 rounded bg-background border border-border text-on-surface font-mono text-mono-sm"
              />
            </label>
            <div className="md:col-span-2 flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowTechModal(false)}
                className="px-4 py-2 rounded bg-elevated font-label text-label-md text-on-surface-muted"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={savingTech}
                className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg"
              >
                {savingTech ? 'Đang lưu...' : 'Lưu kỹ thuật'}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {/* Main Content Grid */}
      {loading ? (
        <LoadingCard label="Đang truy vấn Kho kiến thức sáng tạo (SQLite FTS5)..." />
      ) : viewMode === 'styles' ? (
        styles.length === 0 ? (
          <EmptyState
            icon="psychology"
            title="Chưa có bộ sưu tập phong cách nào"
            description="Hãy phân tích video trong Phòng lab phân tích video tham khảo rồi bấm 'Lưu vào kho kiến thức sáng tạo', hoặc tự tạo bộ sưu tập mới ngay tại đây."
            action={
              <div className="flex flex-wrap gap-2 justify-center">
                <Link
                  to="/video-reference-lab"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
                >
                  <Icon name="science" className="text-[18px]" />
                  <span>Đi tới Phòng lab video</span>
                </Link>
                <button
                  type="button"
                  onClick={() => setShowCreateStyle(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  <Icon name="create_new_folder" className="text-[18px]" />
                  <span>Tạo bộ sưu tập đầu tiên</span>
                </button>
              </div>
            }
          />
        ) : (
          <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-xl">
            {styles.map((style) => (
              <article
                key={style.id}
                className="bg-panel border border-border rounded-md overflow-hidden flex flex-col justify-between hover:border-primary/60 transition-colors"
              >
                <div>
                  <div className="relative aspect-video bg-sidebar border-b border-border flex items-center justify-center overflow-hidden">
                    {style.cover_url ? (
                      <img
                        src={style.cover_url}
                        alt={style.name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <Icon name="style" className="text-on-surface-muted text-[34px]" />
                    )}
                    <span className="absolute top-3 left-3 px-2 py-0.5 rounded bg-background/90 border border-border font-label text-label-sm text-on-surface">
                      {style.category_label}
                    </span>
                    <span className="absolute bottom-3 right-3 px-2 py-0.5 rounded bg-background/90 border border-border font-mono text-mono-xs text-on-surface tabular-nums">
                      {style.sources_count} video · {style.techniques_count} kỹ thuật
                    </span>
                  </div>
                  <div className="p-4 flex flex-col gap-3">
                    <div className="flex flex-col gap-1">
                      <div className="flex items-center justify-between gap-2">
                        <h2 className="font-headline text-title-lg text-on-surface line-clamp-2">
                          {style.name}
                        </h2>
                        {style.is_archived && <Badge tone="neutral">Lưu trữ</Badge>}
                      </div>
                      <p className="font-body text-body-sm text-on-surface-muted line-clamp-2">
                        {style.summary || 'Chưa có mô tả tóm tắt.'}
                      </p>
                    </div>
                    {style.tags.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {style.tags.slice(0, 4).map((tag) => (
                          <span
                            key={tag}
                            className="px-2 py-0.5 rounded bg-elevated text-on-elevated font-label text-label-sm"
                          >
                            {tag}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
                <div className="px-4 py-3 border-t border-border bg-sidebar flex items-center justify-between gap-2">
                  <span className="font-mono text-mono-xs text-on-surface-muted tabular-nums">
                    {formatDateTimeVN(style.updated_at)}
                  </span>
                  <Link
                    to={`/knowledge-detail?styleId=${style.id}`}
                    className="inline-flex items-center gap-1 font-label text-label-md text-primary hover:underline shrink-0"
                  >
                    <span>Xem chi tiết</span>
                    <Icon name="arrow_forward" className="text-[16px]" />
                  </Link>
                </div>
              </article>
            ))}
          </section>
        )
      ) : (
        /* Techniques Library View (supports Edit / Merge / Split / Archive + Provenance) */
        <div className="flex flex-col gap-4">
          {selectedForMerge.size >= 2 && (
            <Panel className="p-4 border-primary flex flex-wrap items-center justify-between gap-3">
              <span className="font-label text-label-md text-on-surface">
                Đã chọn {selectedForMerge.size} kỹ thuật để gộp (Merge)
              </span>
              {!showMergeBox ? (
                <button
                  type="button"
                  onClick={() => setShowMergeBox(true)}
                  className="px-3.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Gộp thành 1 kỹ thuật
                </button>
              ) : (
                <form onSubmit={handleMergeSubmit} className="flex flex-wrap items-center gap-2">
                  <input
                    type="text"
                    required
                    value={mergeName}
                    onChange={(e) => setMergeName(e.target.value)}
                    placeholder="Tên kỹ thuật sau khi gộp..."
                    className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm w-64"
                  />
                  <button
                    type="submit"
                    className="px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm"
                  >
                    Xác nhận gộp
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowMergeBox(false)}
                    className="px-2.5 py-1.5 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
                  >
                    Hủy
                  </button>
                </form>
              )}
            </Panel>
          )}

          {splittingTech && (
            <Panel className="p-4 border-secondary flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-headline text-title-lg text-on-surface">
                  Tách kỹ thuật: {splittingTech.name}
                </span>
                <button type="button" onClick={() => setSplittingTech(null)} className="text-on-surface-muted">
                  <Icon name="close" />
                </button>
              </div>
              <form onSubmit={handleSplitSubmit} className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <input
                  type="text"
                  required
                  value={splitPart1}
                  onChange={(e) => setSplitPart1(e.target.value)}
                  placeholder="Tên kỹ thuật tách #1..."
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                />
                <input
                  type="text"
                  required
                  value={splitPart2}
                  onChange={(e) => setSplitPart2(e.target.value)}
                  placeholder="Tên kỹ thuật tách #2..."
                  className="h-9 px-3 rounded bg-background border border-border text-on-surface font-body text-body-sm"
                />
                <div className="md:col-span-2 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setSplittingTech(null)}
                    className="px-3 py-1.5 rounded bg-elevated font-label text-label-sm text-on-surface-muted"
                  >
                    Hủy
                  </button>
                  <button
                    type="submit"
                    className="px-3.5 py-1.5 rounded bg-secondary text-on-secondary font-label text-label-sm"
                  >
                    Xác nhận tách
                  </button>
                </div>
              </form>
            </Panel>
          )}

          {techniques.length === 0 ? (
            <EmptyState
              icon="psychology"
              title="Chưa có kỹ thuật sáng tạo nào phù hợp"
              description="Duyệt bài học từ báo cáo phân tích video (M2) hoặc thêm kỹ thuật sáng tạo thủ công để bắt đầu xây dựng kho tri thức."
              action={
                <button
                  type="button"
                  onClick={openCreateTech}
                  className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Thêm kỹ thuật mới
                </button>
              }
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
              {techniques.map((tech) => (
                <Panel key={tech.id} className="p-4 flex flex-col justify-between gap-3">
                  <div className="flex flex-col gap-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <label className="flex items-start gap-2.5 cursor-pointer min-w-0">
                        <input
                          type="checkbox"
                          checked={selectedForMerge.has(tech.id)}
                          onChange={() => toggleMergeCheck(tech.id)}
                          className="mt-1 accent-[#8B7CFF]"
                        />
                        <div className="min-w-0">
                          <h3 className="font-headline text-title-lg text-on-surface leading-snug">
                            {tech.name}
                          </h3>
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            <Badge tone="secondary">{tech.category_label}</Badge>
                            {tech.user_rating > 0 && (
                              <Badge tone="warning" mono>
                                ★ {tech.user_rating}/5
                              </Badge>
                            )}
                            {tech.is_archived && <Badge tone="neutral">Đã lưu trữ</Badge>}
                          </div>
                        </div>
                      </label>

                      {tech.evidence_keyframe_url && (
                        <img
                          src={tech.evidence_keyframe_url}
                          alt={tech.name}
                          className="w-20 aspect-video rounded object-cover border border-border shrink-0"
                        />
                      )}
                    </div>

                    <p className="font-body text-body-sm text-on-surface-muted">{tech.explanation}</p>

                    {tech.prompt_fragment && (
                      <code className="block p-2 rounded bg-background border border-border font-mono text-[11px] text-secondary">
                        {tech.prompt_fragment}
                      </code>
                    )}

                    {/* Provenance Strip */}
                    {tech.source_reference_video_id && (
                      <div className="flex flex-wrap items-center gap-2 text-body-sm font-mono text-[11px] text-on-surface-muted bg-sidebar px-2.5 py-1.5 rounded border border-border">
                        <Icon name="verified" className="text-success text-[14px]" />
                        <Link
                          to={`/video-analysis-report?refId=${tech.source_reference_video_id}`}
                          className="text-secondary hover:underline truncate"
                        >
                          Nguồn: {tech.source_video_title ?? 'Video tham khảo'}
                        </Link>
                        {tech.evidence_start_ms !== null && (
                          <span>
                            · {formatMs(tech.evidence_start_ms)}
                            {tech.evidence_end_ms !== null ? `–${formatMs(tech.evidence_end_ms)}` : ''}
                          </span>
                        )}
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-border">
                    <div className="flex flex-wrap gap-1">
                      {tech.tags.slice(0, 3).map((tag) => (
                        <span key={tag} className="px-2 py-0.5 rounded bg-elevated font-label text-[11px] text-on-surface-muted">
                          {tag}
                        </span>
                      ))}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => openEditTech(tech)}
                        className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-sm text-on-surface"
                      >
                        Sửa
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setSplittingTech(tech);
                          setSplitPart1(`${tech.name} (Phần 1)`);
                          setSplitPart2(`${tech.name} (Phần 2)`);
                        }}
                        className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-sm text-on-surface"
                      >
                        Tách
                      </button>
                      <button
                        type="button"
                        onClick={() => handleToggleArchiveTech(tech)}
                        className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-warning font-label text-label-sm text-on-surface-muted"
                      >
                        {tech.is_archived ? 'Khôi phục' : 'Lưu trữ'}
                      </button>
                    </div>
                  </div>
                </Panel>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
