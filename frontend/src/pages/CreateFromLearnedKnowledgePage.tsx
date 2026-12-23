import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, ApiClientError } from '../api/client';
import type {
  ApplicationMode,
  ApplyKnowledgeResult,
  ContentMode,
  CreativeTechniqueItem,
  PlatformType,
  RetrievePreviewData,
  StyleCollectionListItem,
} from '../types/api';
import { formatMs, formatNumber } from '../utils/format';
import { Badge, EmptyState, ErrorBanner, Icon, LoadingCard, Panel } from '../components/ui/Primitives';

const APPLY_MODES: Array<{
  id: ApplicationMode;
  label: string;
  description?: string;
  recommended?: boolean;
}> = [
  { id: 'CAMERA', label: 'Chỉ áp dụng cách quay & góc máy' },
  { id: 'EDITING', label: 'Áp dụng cách dựng & nhịp cắt' },
  { id: 'VISUAL', label: 'Áp dụng phong cách hình ảnh & ánh sáng' },
  { id: 'STORYTELLING', label: 'Áp dụng cấu trúc storytelling' },
  { id: 'AUDIO', label: 'Áp dụng âm thanh & nhịp đọc' },
  {
    id: 'COMBINED',
    label: 'Kết hợp toàn bộ kỹ thuật đã chọn',
    description: 'Đồng bộ cấu trúc kể chuyện, góc quay, ánh sáng, nhịp dựng và âm thanh trên nội dung mới 100% nguyên bản.',
    recommended: true,
  },
];

export function CreateFromLearnedKnowledgePage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  // Step 01: New Topic Config
  const [topic, setTopic] = useState('');
  const [title, setTitle] = useState('');
  const [platform, setPlatform] = useState<PlatformType>('YOUTUBE');
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [targetDurationSec, setTargetDurationSec] = useState(240);
  const [language, setLanguage] = useState('vi');
  const [contentMode, setContentMode] = useState<ContentMode>('KNOWLEDGE_BASED');
  const [narrationStyle, setNarrationStyle] = useState('Kể chuyện trực quan, trầm ấm');
  const [tone, setTone] = useState('Chuyên nghiệp, cuốn hút');
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  // Step 02: Styles & Techniques from Creative Knowledge Base
  const [styles, setStyles] = useState<StyleCollectionListItem[]>([]);
  const [techniques, setTechniques] = useState<CreativeTechniqueItem[]>([]);
  const [selectedStyleIds, setSelectedStyleIds] = useState<Set<string>>(new Set());
  const [selectedTechniqueIds, setSelectedTechniqueIds] = useState<Set<string>>(new Set());
  const [includeFtsSuggestions, setIncludeFtsSuggestions] = useState(true);
  const [showIndividualTechs, setShowIndividualTechs] = useState(false);

  // Step 03: Mode & Originality Guard
  const [applicationMode, setApplicationMode] = useState<ApplicationMode>('COMBINED');
  const [originalityStrictness, setOriginalityStrictness] = useState<'HIGH' | 'BALANCED'>('HIGH');

  // Live RAG Preview & Generation Result
  const [preview, setPreview] = useState<RetrievePreviewData | null>(null);
  const [result, setResult] = useState<ApplyKnowledgeResult | null>(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string; code?: string } | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const [sList, tList] = await Promise.all([api.listStyles(), api.listTechniques()]);
        setStyles(sList);
        setTechniques(tList);
        const paramStyle = searchParams.get('styleId');
        if (paramStyle && sList.some((s) => s.id === paramStyle)) {
          setSelectedStyleIds(new Set([paramStyle]));
        } else if (sList.length > 0) {
          setSelectedStyleIds(new Set([sList[0].id]));
        } else if (tList.length > 0) {
          setShowIndividualTechs(true);
          setSelectedTechniqueIds(new Set([tList[0].id]));
        }
      } catch (err) {
        setErrorBanner({
          message: err instanceof Error ? err.message : 'Không thể tải Kho kiến thức sáng tạo.',
        });
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, []);

  // Debounced live RAG retrieval preview
  useEffect(() => {
    if (loading) return;
    const timer = window.setTimeout(() => {
      void api
        .retrieveKnowledgePreview({
          topic: topic.trim(),
          style_ids: Array.from(selectedStyleIds),
          technique_ids: Array.from(selectedTechniqueIds),
          application_mode: applicationMode,
          include_fts_suggestions: includeFtsSuggestions,
          max_techniques: 12,
        })
        .then(setPreview)
        .catch(() => setPreview(null));
    }, 220);
    return () => window.clearTimeout(timer);
  }, [
    loading,
    topic,
    selectedStyleIds,
    selectedTechniqueIds,
    applicationMode,
    includeFtsSuggestions,
  ]);

  const toggleStyle = (id: string) => {
    setSelectedStyleIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleTechnique = (id: string) => {
    setSelectedTechniqueIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handlePlatformChange = (p: PlatformType) => {
    setPlatform(p);
    if (p === 'TIKTOK' || p === 'SHORTS' || p === 'FACEBOOK_REELS') {
      setAspectRatio('9:16');
      setTargetDurationSec(60);
    } else {
      setAspectRatio('16:9');
      if (targetDurationSec < 120) setTargetDurationSec(240);
    }
  };

  const handleGenerate = async () => {
    if (!topic.trim()) {
      setErrorBanner({ message: 'Vui lòng nhập chủ đề hoặc ý tưởng video mới ở Bước 01.' });
      return;
    }
    setGenerating(true);
    setErrorBanner(null);
    try {
      const res = await api.applyKnowledgeToProject({
        title: title.trim() || undefined,
        topic: topic.trim(),
        platform,
        aspect_ratio: aspectRatio,
        target_duration_sec: targetDurationSec,
        language,
        tone,
        content_mode: contentMode,
        narration_style: narrationStyle,
        additional_instructions: additionalInstructions.trim() || undefined,
        style_ids: Array.from(selectedStyleIds),
        technique_ids: Array.from(selectedTechniqueIds),
        application_mode: applicationMode,
        include_fts_suggestions: includeFtsSuggestions,
        originality_strictness: originalityStrictness,
      });
      setResult(res);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorBanner({ code: err.code, message: err.message, detail: err.detail });
      } else {
        setErrorBanner({
          message: err instanceof Error ? err.message : 'Không thể tạo nội dung từ kiến thức đã học.',
        });
      }
    } finally {
      setGenerating(false);
    }
  };

  const hasAnyKnowledge = styles.length > 0 || techniques.length > 0;
  const activeModeObj = APPLY_MODES.find((m) => m.id === applicationMode) ?? APPLY_MODES[5];

  if (loading) {
    return <LoadingCard label="Đang tải phong cách và kỹ thuật từ Kho kiến thức sáng tạo..." />;
  }

  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      {/* Left 8 cols: 3-Step Creation Flow + Generated Report */}
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-headline text-headline-lg text-on-surface">
              Tạo nội dung mới từ kiến thức đã học
            </h1>
            <Badge tone="secondary">Truy xuất RAG · SQLite FTS5</Badge>
          </div>
          <p className="font-body text-body-md text-on-surface-muted">
            Nhập chủ đề mới, chọn các bộ sưu tập phong cách hoặc kỹ thuật đã lưu để Gemini tổng hợp Content Brief, kịch bản và đề xuất phân cảnh hoàn toàn nguyên bản.
          </p>
        </section>

        {errorBanner && (
          <ErrorBanner
            title={
              errorBanner.code === 'PROVIDER_NOT_CONFIGURED'
                ? 'Chưa cấu hình GEMINI_API_KEY'
                : 'Không thể tạo nội dung từ kiến thức'
            }
            message={errorBanner.message}
            detail={errorBanner.detail}
            action={
              errorBanner.code === 'PROVIDER_NOT_CONFIGURED' ? (
                <Link
                  to="/ai-providers"
                  className="px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  Cấu hình Gemini
                </Link>
              ) : undefined
            }
          />
        )}

        {/* Step 01: New Content Topic matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-mono-xs">
                01
              </span>
              <h2 className="font-headline text-title-lg text-on-surface">Nội dung mới</h2>
            </div>
            <span className="font-body text-body-sm text-on-surface-muted">Bắt buộc</span>
          </div>

          <label className="flex flex-col gap-1">
            <span className="font-label text-label-md text-on-surface-muted">
              Chủ đề hoặc ý tưởng video mới *
            </span>
            <textarea
              rows={3}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Ví dụ: Hành trình khám phá Pin thể rắn thế hệ mới: Cơ chế hoạt động và tác động đến xe điện tại Việt Nam..."
              className="w-full p-3 rounded bg-sidebar border border-border font-body text-body-md text-on-surface placeholder:text-on-surface-muted focus:outline-none focus:border-primary"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Thời lượng mục tiêu</span>
              <select
                value={targetDurationSec}
                onChange={(e) => setTargetDurationSec(Number(e.target.value))}
                className="h-10 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              >
                <option value={60}>60 giây (TikTok / Shorts)</option>
                <option value={180}>3 phút (Nhịp gọn)</option>
                <option value={240}>3 – 5 phút (Chuyên sâu)</option>
                <option value={480}>8 – 10 phút (Tài liệu)</option>
              </select>
            </label>

            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Nền tảng &amp; Khung hình</span>
              <select
                value={platform}
                onChange={(e) => handlePlatformChange(e.target.value as PlatformType)}
                className="h-10 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              >
                <option value="YOUTUBE">YouTube · 16:9 Ngang</option>
                <option value="TIKTOK">TikTok · 9:16 Dọc</option>
                <option value="SHORTS">YouTube Shorts · 9:16 Dọc</option>
                <option value="FACEBOOK_REELS">Facebook Reels · 9:16 Dọc</option>
                <option value="PODCAST">Podcast · 16:9</option>
              </select>
            </label>

            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Ngôn ngữ &amp; Chế độ</span>
              <select
                value={contentMode}
                onChange={(e) => setContentMode(e.target.value as ContentMode)}
                className="h-10 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              >
                <option value="KNOWLEDGE_BASED">Chia sẻ kiến thức</option>
                <option value="PERSONAL_EXPERIENCE">Chia sẻ kinh nghiệm</option>
                <option value="CREATIVE_STORYTELLING">Kể chuyện sáng tạo</option>
              </select>
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Tiêu đề dự án (tùy chọn)</span>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Để trống để AI đề xuất..."
                className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Phong cách lời dẫn</span>
              <input
                type="text"
                value={narrationStyle}
                onChange={(e) => setNarrationStyle(e.target.value)}
                className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Giọng điệu (Tone)</span>
              <input
                type="text"
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              />
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Ngôn ngữ kịch bản</span>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              >
                <option value="vi">Tiếng Việt</option>
                <option value="en">Tiếng Anh</option>
              </select>
            </label>
            <label className="sm:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-muted">Hướng dẫn bổ sung (tùy chọn)</span>
              <input
                type="text"
                value={additionalInstructions}
                onChange={(e) => setAdditionalInstructions(e.target.value)}
                placeholder="Yêu cầu góc tiếp cận, ví dụ cụ thể hoặc điều cần tránh..."
                className="h-9 px-3 rounded bg-sidebar border border-border font-body text-body-sm text-on-surface"
              />
            </label>
          </div>
        </Panel>

        {/* Step 02: Select Reference Styles & Individual Techniques matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-mono-xs">
                02
              </span>
              <h2 className="font-headline text-title-lg text-on-surface">
                Chọn phong cách &amp; kỹ thuật tham khảo
              </h2>
            </div>
            <Badge tone={selectedStyleIds.size + selectedTechniqueIds.size > 0 ? 'success' : 'neutral'}>
              Đã chọn {selectedStyleIds.size} bộ sưu tập · {selectedTechniqueIds.size} kỹ thuật lẻ
            </Badge>
          </div>

          {!hasAnyKnowledge ? (
            <EmptyState
              icon="psychology"
              title="Kho kiến thức sáng tạo đang trống"
              description="Hãy phân tích video tham khảo (M2) rồi lưu bài học vào Kho kiến thức sáng tạo (M3), hoặc thêm kỹ thuật thủ công trước khi áp dụng tạo nội dung mới."
              action={
                <Link
                  to="/creative-knowledge-base"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md"
                >
                  <Icon name="psychology" className="text-[18px]" />
                  <span>Mở Kho kiến thức sáng tạo</span>
                </Link>
              }
            />
          ) : (
            <>
              {styles.length > 0 && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {styles.map((style) => {
                    const checked = selectedStyleIds.has(style.id);
                    return (
                      <label
                        key={style.id}
                        className={`rounded-md overflow-hidden flex flex-col cursor-pointer transition-colors border ${
                          checked
                            ? 'bg-elevated border-primary ring-1 ring-primary'
                            : 'bg-sidebar border-border hover:border-secondary/60'
                        }`}
                      >
                        <div className="relative aspect-video bg-background border-b border-border flex items-center justify-center overflow-hidden">
                          {style.cover_url ? (
                            <img
                              src={style.cover_url}
                              alt={style.name}
                              className={`w-full h-full object-cover ${checked ? '' : 'opacity-80'}`}
                            />
                          ) : (
                            <Icon name="style" className="text-on-surface-muted text-[28px]" />
                          )}
                          <div className="absolute top-2 right-2">
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleStyle(style.id)}
                              className="h-4 w-4 rounded accent-[#8B7CFF]"
                            />
                          </div>
                          <span className="absolute bottom-2 left-2 px-1.5 py-0.5 rounded bg-background/90 border border-border font-mono text-[11px] text-on-surface">
                            {style.techniques_count} kỹ thuật
                          </span>
                        </div>
                        <div className="p-3 flex flex-col gap-1">
                          <span className="font-label text-label-sm text-secondary">
                            {style.category_label}
                          </span>
                          <span className="font-title text-title-md text-on-surface line-clamp-2 leading-snug">
                            {style.name}
                          </span>
                        </div>
                      </label>
                    );
                  })}
                </div>
              )}

              {/* Toggle individual techniques selection */}
              <div className="pt-2 border-t border-border flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setShowIndividualTechs((v) => !v)}
                  className="inline-flex items-center gap-1.5 font-label text-label-md text-secondary hover:underline"
                >
                  <Icon name={showIndividualTechs ? 'expand_less' : 'expand_more'} className="text-[18px]" />
                  <span>
                    {showIndividualTechs
                      ? 'Ẩn danh sách kỹ thuật sáng tạo lẻ'
                      : `Chọn thêm từ ${techniques.length} kỹ thuật sáng tạo lẻ`}
                  </span>
                </button>

                <label className="inline-flex items-center gap-2 cursor-pointer font-body text-body-sm text-on-surface-muted">
                  <input
                    type="checkbox"
                    checked={includeFtsSuggestions}
                    onChange={(e) => setIncludeFtsSuggestions(e.target.checked)}
                    className="accent-[#55B8C8]"
                  />
                  <span>Tự động gợi ý thêm kỹ thuật liên quan bằng FTS5</span>
                </label>
              </div>

              {showIndividualTechs && techniques.length > 0 && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-h-60 overflow-y-auto pr-1">
                  {techniques.map((t) => {
                    const checked = selectedTechniqueIds.has(t.id);
                    return (
                      <label
                        key={t.id}
                        className={`cursor-pointer p-2.5 rounded border flex items-start gap-2.5 transition-colors ${
                          checked
                            ? 'bg-elevated border-secondary'
                            : 'bg-sidebar border-border hover:bg-elevated/40'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleTechnique(t.id)}
                          className="mt-1 accent-[#55B8C8]"
                        />
                        <div className="min-w-0">
                          <span className="font-label text-label-md text-on-surface block truncate">
                            {t.name}
                          </span>
                          <span className="font-body text-body-sm text-on-surface-muted">
                            {t.category_label}
                            {t.source_video_title ? ` · ${t.source_video_title}` : ''}
                          </span>
                        </div>
                      </label>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </Panel>

        {/* Step 03: Application Mode matching Stitch */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex items-center gap-2.5">
            <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-mono-xs">
              03
            </span>
            <h2 className="font-headline text-title-lg text-on-surface">Cách áp dụng</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {APPLY_MODES.map((m) => {
              const selected = applicationMode === m.id;
              return (
                <label
                  key={m.id}
                  className={`cursor-pointer p-3.5 rounded border flex items-center justify-between gap-3 transition-colors ${
                    m.recommended ? 'sm:col-span-2' : ''
                  } ${
                    selected
                      ? 'bg-elevated border-primary'
                      : 'bg-sidebar border-border hover:bg-elevated/50'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <input
                      type="radio"
                      name="applicationMode"
                      checked={selected}
                      onChange={() => setApplicationMode(m.id)}
                      className="h-4 w-4 accent-[#8B7CFF] shrink-0"
                    />
                    <div className="flex flex-col">
                      <span className="font-label text-label-md text-on-surface">{m.label}</span>
                      {m.description && (
                        <span className="font-body text-body-sm text-on-surface-muted">
                          {m.description}
                        </span>
                      )}
                    </div>
                  </div>
                  {m.recommended && <Badge tone="primary">Khuyên dùng</Badge>}
                </label>
              );
            })}
          </div>
        </Panel>

        {/* Generated Result & Technique Attribution Report */}
        {result && (
          <Panel className="p-gutter-xl border-success/60 flex flex-col gap-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex flex-col gap-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="success">Đã tạo &amp; lưu dự án mới</Badge>
                  <Badge tone={result.originality_check.passed ? 'secondary' : 'warning'}>
                    {result.originality_check.passed
                      ? `Đạt kiểm tra nguyên bản (${result.originality_check.max_source_overlap_percent}% trùng)`
                      : `Cảnh báo nguyên bản (${result.originality_check.max_source_overlap_percent}% trùng)`}
                  </Badge>
                </div>
                <h2 className="font-headline text-headline-md text-on-surface">
                  {result.project_title}
                </h2>
                <span className="font-mono text-mono-xs text-on-surface-muted">
                  Model: {result.model}
                  {result.usage?.total_tokens ? ` · ${formatNumber(result.usage.total_tokens)} token` : ''}
                  {' · '}
                  {result.application_mode_label}
                </span>
              </div>

              <button
                type="button"
                onClick={() => navigate(`/knowledge-studio?projectId=${result.project_id}`)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 shrink-0"
              >
                <Icon name="edit_note" className="text-[18px]" />
                <span>Mở trong Studio kiến thức →</span>
              </button>
            </div>

            {/* Originality Verification Summary */}
            <div className="p-3.5 rounded bg-sidebar border border-border flex flex-col gap-1.5">
              <span className="font-label text-label-sm uppercase text-success">
                Báo cáo kiểm tra tính nguyên bản
              </span>
              <p className="font-body text-body-sm text-on-surface">{result.originality_statement}</p>
              <p className="font-mono text-mono-xs text-on-surface-muted">
                {result.originality_check.summary}
              </p>
            </div>

            {/* Technique Attribution Table */}
            <div className="flex flex-col gap-2.5">
              <h3 className="font-headline text-title-lg text-on-surface">
                Giải thích kỹ thuật đã áp dụng ({result.applications.length})
              </h3>
              <div className="flex flex-col gap-2">
                {result.applications.map((app) => (
                  <div
                    key={app.id}
                    className="p-3 rounded bg-sidebar border border-border flex flex-col gap-1"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-title text-title-md text-primary">
                        {app.technique_name}
                      </span>
                      <Badge tone="secondary">{app.applied_to_section}</Badge>
                    </div>
                    <p className="font-body text-body-sm text-on-surface">{app.how_applied}</p>
                    <span className="font-mono text-[11px] text-on-surface-muted">
                      Nguồn kiến thức: {app.style_name || 'Kỹ thuật lẻ'}
                      {app.source_video_title ? ` · Video gốc: ${app.source_video_title}` : ''}
                      {app.evidence_timestamp_ms !== null
                        ? ` · Mốc ${formatMs(app.evidence_timestamp_ms)}`
                        : ''}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Storyboard Proposals */}
            {result.storyboard_proposals.length > 0 && (
              <div className="flex flex-col gap-2.5">
                <h3 className="font-headline text-title-lg text-on-surface">
                  Đề xuất Storyboard sơ bộ ({result.storyboard_proposals.length} cảnh)
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {result.storyboard_proposals.map((sc) => (
                    <div
                      key={sc.scene_no}
                      className="p-3.5 rounded bg-sidebar border border-border flex flex-col gap-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-title text-title-md text-on-surface">
                          Cảnh {String(sc.scene_no).padStart(2, '0')} · {sc.title}
                        </span>
                        <Badge tone="neutral" mono>
                          {sc.duration_sec}s
                        </Badge>
                      </div>
                      <span className="font-mono text-[11px] text-secondary">
                        {sc.shot_type} · {sc.camera_movement}
                      </span>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        <strong>Ánh sáng/Màu:</strong> {sc.lighting_color}
                      </p>
                      <p className="font-body text-body-sm text-on-surface-muted">
                        <strong>Dựng:</strong> {sc.editing_note}
                      </p>
                      {sc.visual_prompt_idea && (
                        <code className="block p-2 rounded bg-background border border-border font-mono text-[11px] text-on-surface">
                          {sc.visual_prompt_idea}
                        </code>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Panel>
        )}
      </div>

      {/* Right Column (4 cols): Originality Guard + Live RAG Preview + Launch CTA */}
      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        {/* Originality Guard Settings */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <div className="flex items-center gap-2">
            <Icon name="verified_user" className="text-success text-[20px]" />
            <h2 className="font-headline text-title-lg text-on-surface">
              Bảo vệ tính nguyên bản
            </h2>
          </div>

          <div className="p-3 rounded bg-success-container/60 border border-success/40 flex items-start gap-2.5">
            <Icon name="info" className="text-on-success-container text-[18px] shrink-0 mt-0.5" />
            <p className="font-body text-body-sm text-on-success-container">
              AI chỉ học nguyên lý quay dựng, ánh sáng và cấu trúc kể chuyện — tuyệt đối không sao chép lời thoại, nhân vật hay cảnh đặc trưng của video nguồn. Hệ thống kiểm tra trùng lặp thực tế với transcript gốc sau khi tạo.
            </p>
          </div>

          <div className="flex flex-col gap-1.5">
            <span className="font-label text-label-sm text-on-surface-muted">
              Mức kiểm soát chống trùng lặp (n-gram Guard)
            </span>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setOriginalityStrictness('HIGH')}
                className={`p-2.5 rounded border font-label text-label-sm text-left ${
                  originalityStrictness === 'HIGH'
                    ? 'bg-elevated border-success text-on-surface'
                    : 'bg-sidebar border-border text-on-surface-muted'
                }`}
              >
                Chặt chẽ (&lt; 8%)
              </button>
              <button
                type="button"
                onClick={() => setOriginalityStrictness('BALANCED')}
                className={`p-2.5 rounded border font-label text-label-sm text-left ${
                  originalityStrictness === 'BALANCED'
                    ? 'bg-elevated border-secondary text-on-surface'
                    : 'bg-sidebar border-border text-on-surface-muted'
                }`}
              >
                Cân bằng (&lt; 15%)
              </button>
            </div>
          </div>
        </Panel>

        {/* Synthesis Summary & Launch CTA */}
        <Panel className="p-gutter-xl flex flex-col gap-4">
          <h2 className="font-headline text-title-lg text-on-surface">
            Tóm tắt cấu hình tạo nội dung
          </h2>

          <div className="flex flex-col gap-2 p-3.5 rounded bg-sidebar border border-border">
            <div className="flex items-center justify-between gap-2">
              <span className="font-body text-body-sm text-on-surface-muted">Bộ sưu tập đã chọn</span>
              <span className="font-mono text-mono-xs text-on-surface">
                {selectedStyleIds.size} bộ sưu tập
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-body text-body-sm text-on-surface-muted">Kỹ thuật sẽ đưa vào AI</span>
              <span className="font-mono text-mono-xs text-secondary">
                {preview?.total_retrieved_techniques ?? 0} kỹ thuật
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-body text-body-sm text-on-surface-muted">Chế độ áp dụng</span>
              <span className="font-label text-label-sm text-on-surface text-right">
                {activeModeObj.label}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-body text-body-sm text-on-surface-muted">Ước tính chi phí</span>
              <span className="font-mono text-mono-xs text-on-surface-muted">
                Chưa xác định (theo token)
              </span>
            </div>
          </div>

          <button
            type="button"
            disabled={generating || !topic.trim() || (preview?.total_retrieved_techniques ?? 0) === 0}
            onClick={handleGenerate}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded bg-primary text-on-primary hover:opacity-90 disabled:opacity-40 font-label text-label-lg transition-opacity"
          >
            <Icon
              name={generating ? 'progress_activity' : 'auto_awesome'}
              className={`text-[20px] ${generating ? 'animate-spin' : ''}`}
            />
            <span>
              {generating
                ? 'Gemini đang tổng hợp nội dung...'
                : 'Tạo nội dung mới từ kiến thức đã học'}
            </span>
          </button>
        </Panel>

        {/* Live RAG Context Preview */}
        <Panel className="p-gutter-xl flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-headline text-title-lg text-on-surface">
              Ngữ cảnh tri thức truy xuất (RAG)
            </h2>
            <Badge tone="secondary" mono>
              {preview?.total_retrieved_techniques ?? 0} mục
            </Badge>
          </div>
          {!preview || preview.techniques.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              Chọn ít nhất 1 phong cách hoặc kỹ thuật ở Bước 02 (hoặc nhập chủ đề để FTS5 gợi ý) để xem danh sách kỹ thuật sẽ gửi tới Gemini.
            </p>
          ) : (
            <div className="flex flex-col gap-2 max-h-72 overflow-y-auto">
              {preview.techniques.map((t) => (
                <div
                  key={t.technique_id}
                  className="p-2.5 rounded bg-sidebar border border-border flex flex-col gap-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-label text-label-md text-on-surface truncate">
                      {t.name}
                    </span>
                    <Badge
                      tone={t.retrieval_source === 'FTS5_TOPIC_MATCH' ? 'secondary' : 'primary'}
                    >
                      {t.retrieval_source === 'FTS5_TOPIC_MATCH' ? 'FTS5 gợi ý' : 'Đã chọn'}
                    </Badge>
                  </div>
                  <span className="font-body text-[11px] text-on-surface-muted line-clamp-2">
                    {t.craft_summary || t.explanation}
                  </span>
                  {t.source_video_title && (
                    <span className="font-mono text-[11px] text-on-surface-muted truncate">
                      Nguồn: {t.source_video_title}
                      {t.evidence_start_ms !== null ? ` · ${formatMs(t.evidence_start_ms)}` : ''}
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}
        </Panel>
      </aside>
    </div>
  );
}
