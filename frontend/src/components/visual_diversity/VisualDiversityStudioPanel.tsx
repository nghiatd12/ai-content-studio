import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Player } from '@remotion/player';
import { AIContentStudioVideo } from '../../../../remotion/src/composition/AIContentStudioVideo';
import {
  computeTotalFrames,
  type MotionCompositionProps,
} from '../../../../remotion/src/composition/types';
import { api, ApiClientError } from '../../api/client';
import type {
  KeyframeCompareData,
  LookDevSpecData,
  RemotionWorkspaceData,
  ShotDiversityReportData,
  VisualCreativeBriefData,
  VisualDiversityCatalogData,
  VisualQAReportData,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../ui/Primitives';

interface Props {
  projectId: string;
  projectTitle: string;
  remotionWs: RemotionWorkspaceData | null;
  onRefresh: () => Promise<void>;
  onSuccess: (msg: string) => void;
}

type VisualSubTab = 'director' | 'bibles' | 'keyframes' | 'lookdev' | 'qa' | 'showcase';

export function VisualDiversityStudioPanel({
  projectId,
  projectTitle,
  remotionWs,
  onRefresh,
  onSuccess,
}: Props) {
  const [catalog, setCatalog] = useState<VisualDiversityCatalogData | null>(null);
  const [briefs, setBriefs] = useState<VisualCreativeBriefData[]>([]);
  const [compareData, setCompareData] = useState<KeyframeCompareData | null>(null);
  const [diversityReport, setDiversityReport] = useState<ShotDiversityReportData | null>(null);
  const [qaReport, setQaReport] = useState<VisualQAReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<VisualSubTab>('director');

  // Creative Director form
  const [selectedStyleKey, setSelectedStyleKey] = useState('CINEMATIC_2_5D_ILLUSTRATION');
  const [topicInput, setTopicInput] = useState(projectTitle);
  const [scriptInput, setScriptInput] = useState('');
  const [audienceInput, setAudienceInput] = useState('Khán giả trẻ yêu nghệ thuật số & công nghệ');
  const [durationSec, setDurationSec] = useState(30);

  // Character & Environment Bible forms
  const [charName, setCharName] = useState('Minh — Nhà thiết kế thế giới tương lai');
  const [charIdentity, setCharIdentity] = useState('Chàng trai trẻ 24 tuổi năng động, mắt sáng, đeo tai nghe cyan');
  const [charClothing, setCharClothing] = useState('Áo khoác cam-xanh hiện đại, balo công nghệ gọn');
  const [envName, setEnvName] = useState('Cầu Ánh Sáng Hoàng Hôn 2.5D');
  const [envLocation, setEnvLocation] = useState('Đô thị trên cao lúc hoàng hôn vàng ấm với đèn lồng bay');

  // Keyframe Gate form
  const [kfStyle, setKfStyle] = useState('CINEMATIC_2_5D_ILLUSTRATION');
  const [kfShot, setKfShot] = useState('DIAGONAL');
  const [kfProvider, setKfProvider] = useState<'LocalAssetProvider' | 'ManualImageImportProvider' | 'GoogleImageProvider'>('LocalAssetProvider');
  const [kfPrompt, setKfPrompt] = useState('Minh họa điện ảnh 2.5D cầu ánh sáng hoàng hôn vàng, đa tầng chiều sâu, đèn lồng ấm áp');
  const [revNotes, setRevNotes] = useState<Record<string, string>>({});
  const manualFileRef = useRef<HTMLInputElement | null>(null);

  // Look-Dev 13 controls
  const [lookDev, setLookDev] = useState<LookDevSpecData>({
    exposure: 0.05,
    contrast: 1.12,
    saturation: 1.14,
    temperature: 0.18,
    tint: 0.02,
    color_grading: 'GOLDEN_TWILIGHT',
    bloom: 0.32,
    depth_of_field: 0.25,
    vignette: 0.28,
    film_grain: 0.06,
    ambient_lighting: 0.58,
    shadows: -0.06,
    highlights: 0.12,
  });

  // Render output state
  const [lastRender, setLastRender] = useState<Record<string, unknown> | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cat, br, cmp, div] = await Promise.all([
        api.getVisualDiversityCatalog(),
        api.listVisualCreativeBriefs(projectId),
        api.compareKeyframeCandidatesM104(projectId),
        api.getShotDiversityReport(projectId),
      ]);
      setCatalog(cat);
      setBriefs(br);
      setCompareData(cmp);
      setDiversityReport(div);
      if (br[0]?.look_dev) {
        setLookDev(br[0].look_dev);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải Visual Quality & Diversity Engine.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setTopicInput(projectTitle);
    void loadAll();
  }, [projectId]);

  const activeStyle = useMemo(
    () => catalog?.styles.find((s) => s.style_key === selectedStyleKey) ?? null,
    [catalog, selectedStyleKey],
  );

  const previewProps = useMemo<MotionCompositionProps | null>(() => {
    const c = remotionWs?.composition_record?.composition;
    if (!c) return null;
    return c as unknown as MotionCompositionProps;
  }, [remotionWs]);

  const totalFrames = useMemo(
    () => (previewProps ? computeTotalFrames(previewProps) : 180),
    [previewProps],
  );

  const handleGenerateBrief = async () => {
    setBusy('brief');
    setError(null);
    try {
      const res = await api.generateVisualCreativeBrief(projectId, {
        topic: topicInput.trim() || projectTitle,
        script: scriptInput,
        target_audience: audienceInput,
        video_duration_sec: durationSec,
        platform: 'TIKTOK',
        selected_style_key: selectedStyleKey,
      });
      setLookDev(res.look_dev);
      await loadAll();
      onSuccess(`Đã tạo Visual Creative Brief v${res.version_no} theo phong cách ${selectedStyleKey}.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo Visual Creative Brief.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveBrief = async (briefId: string) => {
    setBusy('approve_brief');
    setError(null);
    try {
      await api.approveVisualCreativeBrief(projectId, briefId, lookDev);
      await loadAll();
      onSuccess('Đã phê duyệt Visual Creative Brief & cấu hình Look-Dev.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể duyệt Brief.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveCharacterBible = async () => {
    setBusy('char_bible');
    setError(null);
    try {
      await api.upsertCharacterBibleM104(projectId, {
        name: charName.trim(),
        character_identity: charIdentity,
        clothing: charClothing,
        art_style: selectedStyleKey,
        color_palette: activeStyle?.color_palette ?? [],
        is_reusable_library: true,
      });
      await loadAll();
      onSuccess(`Đã lưu Character Bible "${charName.trim()}" vào thư viện tái sử dụng.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu Character Bible.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveEnvBible = async () => {
    setBusy('env_bible');
    setError(null);
    try {
      await api.upsertEnvironmentBibleM104(projectId, {
        name: envName.trim(),
        location: envLocation,
        lighting: activeStyle?.lighting ?? '',
        color_palette: activeStyle?.color_palette ?? [],
        is_reusable_library: true,
      });
      await loadAll();
      onSuccess(`Đã lưu Environment Bible "${envName.trim()}" vào thư viện tái sử dụng.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu Environment Bible.');
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateKeyframes = async () => {
    setBusy('gen_kf');
    setError(null);
    try {
      const cmp = await api.generateKeyframeCandidatesM104(projectId, {
        scene_label: `Ứng viên ${kfStyle}`,
        style_key: kfStyle,
        shot_type: kfShot,
        prompt: kfPrompt,
        provider: kfProvider,
        num_candidates: 3,
        aspect_ratio: '9:16',
        confirm_paid_api: false,
      });
      setCompareData(cmp);
      onSuccess(`Đã tạo 3 ứng viên Keyframe (${kfStyle}) để so sánh và kiểm duyệt.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo ứng viên Keyframe.');
    } finally {
      setBusy(null);
    }
  };

  const handleManualUpload = async (file: File) => {
    setBusy('manual_kf');
    setError(null);
    try {
      await api.importManualKeyframeM104(projectId, file, kfStyle, 'ILLUSTRATION', kfPrompt);
      await loadAll();
      onSuccess(`Đã nhập Keyframe thủ công "${file.name}" từ Google Flow / AI Studio.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể nhập ảnh thủ công.');
    } finally {
      setBusy(null);
    }
  };

  const handleDecideCandidate = async (candidateId: string, decision: 'APPROVE' | 'REJECT' | 'REVISE') => {
    setBusy(`decide_${candidateId}`);
    setError(null);
    try {
      await api.decideKeyframeCandidateM104(projectId, candidateId, decision, revNotes[candidateId]);
      await loadAll();
      onSuccess(
        decision === 'APPROVE'
          ? 'Đã duyệt Keyframe chính thức để đưa vào giai đoạn hoạt họa!'
          : decision === 'REJECT'
            ? 'Đã loại ứng viên Keyframe (tệp gốc vẫn được bảo toàn).'
            : 'Đã lưu ghi chú chỉnh sửa cho ứng viên Keyframe.',
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật trạng thái ứng viên.');
    } finally {
      setBusy(null);
    }
  };

  const handleRunVisualQA = async () => {
    setBusy('qa');
    setError(null);
    try {
      const [div, qa] = await Promise.all([
        api.getShotDiversityReport(projectId),
        api.runVisualQA(projectId),
      ]);
      setDiversityReport(div);
      setQaReport(qa);
      onSuccess(`Đã hoàn tất Kiểm tra Chất lượng Thị giác 11 tiêu chí (${qa.overall_status}) & tạo Contact Sheet.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể chạy Visual QA.');
    } finally {
      setBusy(null);
    }
  };

  const handleBuildShowcase = async (requireApproved: boolean) => {
    setBusy('build_showcase');
    setError(null);
    try {
      await api.buildMultistyleShowcase(projectId, {
        title: `${projectTitle} — Showcase 3 Phong Cách (M10.4)`,
        aspect_ratio: '9:16',
        fps: 30,
        require_approved_keyframes: requireApproved,
        scene_duration_sec: 6,
      });
      await Promise.all([onRefresh(), loadAll()]);
      onSuccess('Đã dựng tổ hợp 3 phong cách riêng biệt (Flat Vector MV + 2.5D Cinematic + Premium 3D Cartoon)!');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể dựng tổ hợp 3 phong cách.');
    } finally {
      setBusy(null);
    }
  };

  const handleRenderShowcase = async (resolutionMode: 'PREVIEW_720P' | 'FINAL_1080P') => {
    setBusy(`render_${resolutionMode}`);
    setError(null);
    try {
      const res = await api.renderMultistyleVideo(projectId, {
        title: `${projectTitle} (M10.4 ${resolutionMode})`,
        resolution_mode: resolutionMode,
        aspect_ratio: '9:16',
        fps: resolutionMode === 'PREVIEW_720P' ? 15 : 30,
        require_approved_keyframes: false,
      });
      setLastRender(res);
      await onRefresh();
      onSuccess(`Đã render thực tế video M10.4 (${resolutionMode}) thành công!`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Render video M10.4 thất bại.');
    } finally {
      setBusy(null);
    }
  };

  if (loading || !catalog) {
    return <LoadingCard label="Đang tải Động cơ Chất lượng & Đa dạng Thị giác (M10.4)..." />;
  }

  return (
    <div className="flex flex-col gap-5">
      {/* Top Banner */}
      <Panel className="p-5 flex flex-wrap items-center justify-between gap-4 border-primary/40">
        <div className="flex flex-col gap-1.5 max-w-3xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="primary">M10.4 · Visual Quality &amp; Diversity Engine</Badge>
            <Badge tone={catalog.free_only_active ? 'success' : 'warning'}>
              {catalog.free_only_active ? 'FREE_ONLY đang bật (0 USD API)' : 'Chế độ API mở'}
            </Badge>
            <Badge tone="secondary">8 Phong cách · 15 Góc máy · 13 Look-Dev · 11 QA</Badge>
          </div>
          <h2 className="font-headline text-headline-md text-on-surface">
            Studio Chất Lượng &amp; Đa Dạng Thị Giác (M10.4)
          </h2>
          <p className="font-body text-body-md text-on-surface-muted">
            Hệ thống Đạo diễn Hình ảnh, 8 Style Blueprint độc lập (Flat Vector 2D, 2.5D Cinematic, Premium 3D Cartoon, Anime, Photorealistic, Infographic, Painterly, Daily Vlog), Cổng duyệt 3 ứng viên Keyframe và Kiểm soát chất lượng 11 tiêu chí.
          </p>
        </div>
      </Panel>

      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* Sub-tabs */}
      <Panel className="p-2 flex flex-wrap items-center gap-1.5">
        {(
          [
            ['director', '1. 8 Phong cách & Đạo diễn hình ảnh', 'auto_awesome'],
            ['bibles', '2. Character & Environment Bible', 'face'],
            ['keyframes', '3. Cổng duyệt Keyframe (3 Ứng viên)', 'compare'],
            ['lookdev', '4. Cinematic Look-Dev (13 kiểm soát)', 'tune'],
            ['qa', '5. Đa dạng góc máy & QA 11 tiêu chí', 'verified'],
            ['showcase', '6. Showcase 3 Phong Cách & Render', 'movie'],
          ] as const
        ).map(([id, label, icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSubTab(id)}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded font-label text-label-sm transition-colors ${
              subTab === id
                ? 'bg-primary text-on-primary'
                : 'text-on-surface-muted hover:text-on-surface hover:bg-elevated'
            }`}
          >
            <Icon name={icon} className="text-[16px]" />
            <span>{label}</span>
          </button>
        ))}
      </Panel>

      {/* TAB 1: 8 Styles & Creative Director */}
      {subTab === 'director' && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <Panel className="xl:col-span-7 p-4 flex flex-col gap-4">
            <h3 className="font-headline text-title-md text-on-surface">
              8 Phong cách Thị giác Độc lập (Style Blueprint 13 trường)
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {catalog.styles.map((st) => {
                const active = st.style_key === selectedStyleKey;
                return (
                  <button
                    key={st.style_key}
                    type="button"
                    onClick={() => {
                      setSelectedStyleKey(st.style_key);
                      setLookDev(st.default_look_dev);
                    }}
                    className={`p-3 rounded border text-left flex flex-col gap-1.5 transition-all ${
                      active ? 'border-primary bg-primary/15' : 'border-border bg-elevated hover:border-primary/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-headline text-title-sm text-on-surface">{st.label}</span>
                      <Badge tone={st.vector_clean_mode ? 'secondary' : 'neutral'}>
                        {st.recommended_renderer}
                      </Badge>
                    </div>
                    <p className="font-body text-[12px] text-on-surface-muted line-clamp-2">{st.tagline}</p>
                    <div className="flex items-center gap-1 pt-1">
                      {st.color_palette.slice(0, 6).map((hex) => (
                        <span
                          key={hex}
                          className="w-4 h-4 rounded-sm border border-white/20"
                          style={{ backgroundColor: hex }}
                          title={hex}
                        />
                      ))}
                    </div>
                  </button>
                );
              })}
            </div>

            {activeStyle && (
              <div className="p-3.5 rounded bg-elevated border border-border grid grid-cols-1 md:grid-cols-2 gap-2.5 text-[12px]">
                <div><strong className="text-primary">Art Direction:</strong> {activeStyle.art_direction}</div>
                <div><strong className="text-primary">Ánh sáng:</strong> {activeStyle.lighting}</div>
                <div><strong className="text-primary">Bố cục:</strong> {activeStyle.composition}</div>
                <div><strong className="text-primary">Ngôn ngữ Camera:</strong> {activeStyle.camera_language}</div>
                <div><strong className="text-primary">Nhân vật:</strong> {activeStyle.character_design}</div>
                <div><strong className="text-primary">Chuyển cảnh:</strong> {activeStyle.transition_style}</div>
              </div>
            )}
          </Panel>

          <Panel className="xl:col-span-5 p-4 flex flex-col gap-3">
            <h3 className="font-headline text-title-md text-on-surface">
              Đạo diễn Hình ảnh — Tạo Visual Creative Brief
            </h3>
            <input
              type="text"
              value={topicInput}
              onChange={(e) => setTopicInput(e.target.value)}
              placeholder="Chủ đề video..."
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
            />
            <input
              type="text"
              value={audienceInput}
              onChange={(e) => setAudienceInput(e.target.value)}
              placeholder="Khán giả mục tiêu..."
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
            />
            <textarea
              rows={3}
              value={scriptInput}
              onChange={(e) => setScriptInput(e.target.value)}
              placeholder="Dán tóm tắt kịch bản (mỗi dòng 1 ý cảnh)..."
              className="p-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
            />
            <div className="flex items-center gap-3">
              <label className="text-body-sm text-on-surface-muted flex items-center gap-2">
                <span>Thời lượng (s):</span>
                <input
                  type="number"
                  min={12}
                  max={180}
                  value={durationSec}
                  onChange={(e) => setDurationSec(Number(e.target.value) || 30)}
                  className="w-20 h-8 px-2 rounded bg-elevated border border-border text-on-surface font-code text-body-sm"
                />
              </label>
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleGenerateBrief}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
              >
                <Icon name="auto_awesome" className="text-[17px]" />
                <span>{busy === 'brief' ? 'Đang tạo...' : 'Tạo Visual Brief'}</span>
              </button>
            </div>

            {briefs.length > 0 && (
              <div className="flex flex-col gap-2 pt-2 border-t border-border">
                <span className="font-label text-label-sm text-on-surface-muted">
                  BRIEF ĐÃ TẠO ({briefs.length})
                </span>
                {briefs.slice(0, 3).map((b) => (
                  <div key={b.id} className="p-3 rounded bg-elevated border border-border flex flex-col gap-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-label text-label-md text-on-surface">{b.title}</span>
                      <Badge tone={b.approval_status === 'APPROVED' ? 'success' : 'warning'}>
                        {b.approval_status} · v{b.version_no}
                      </Badge>
                    </div>
                    <p className="font-body text-[12px] text-on-surface-muted">
                      {String(b.brief.overall_visual_concept ?? '')}
                    </p>
                    {b.approval_status !== 'APPROVED' && (
                      <button
                        type="button"
                        disabled={busy !== null}
                        onClick={() => handleApproveBrief(b.id)}
                        className="self-start px-3 py-1 rounded bg-success text-bg font-label text-label-sm"
                      >
                        Phê duyệt Brief này
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      )}

      {/* TAB 2: Character & Environment Bibles */}
      {subTab === 'bibles' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <Panel className="p-4 flex flex-col gap-3">
            <h3 className="font-headline text-title-md text-on-surface">
              Character Bible Tái Sử Dụng (11 trường chuẩn nhất quán)
            </h3>
            <input
              type="text"
              value={charName}
              onChange={(e) => setCharName(e.target.value)}
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Tên nhân vật..."
            />
            <textarea
              rows={2}
              value={charIdentity}
              onChange={(e) => setCharIdentity(e.target.value)}
              className="p-2.5 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Nhận diện khuôn mặt, tóc, tỉ lệ cơ thể..."
            />
            <input
              type="text"
              value={charClothing}
              onChange={(e) => setCharClothing(e.target.value)}
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Trang phục & bảng màu..."
            />
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleSaveCharacterBible}
              className="self-start h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
            >
              Lưu Character Bible
            </button>
            <div className="text-[12px] text-on-surface-muted pt-2 border-t border-border">
              Thư viện hiện có: <strong>{catalog.creative_memory.character_profiles.length}</strong> hồ sơ nhân vật tái sử dụng.
            </div>
          </Panel>

          <Panel className="p-4 flex flex-col gap-3">
            <h3 className="font-headline text-title-md text-on-surface">
              Environment Bible Đa Tầng (10 trường xây dựng thế giới)
            </h3>
            <input
              type="text"
              value={envName}
              onChange={(e) => setEnvName(e.target.value)}
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Tên bối cảnh / thế giới..."
            />
            <textarea
              rows={3}
              value={envLocation}
              onChange={(e) => setEnvLocation(e.target.value)}
              className="p-2.5 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Kiến trúc, thời tiết, ánh sáng, 4 tầng chiều sâu..."
            />
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleSaveEnvBible}
              className="self-start h-9 px-4 rounded bg-secondary text-bg font-label text-label-md"
            >
              Lưu Environment Bible
            </button>
            <div className="text-[12px] text-on-surface-muted pt-2 border-t border-border">
              Thư viện hiện có: <strong>{catalog.creative_memory.environment_presets.length}</strong> bối cảnh tái sử dụng.
            </div>
          </Panel>
        </div>
      )}

      {/* TAB 3: Keyframe Quality Gate (3 Candidates Compare & Approve) */}
      {subTab === 'keyframes' && (
        <div className="flex flex-col gap-4">
          <Panel className="p-4 flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-headline text-title-md text-on-surface">
                Cổng Kiểm Duyệt Keyframe (Tối đa 3 ứng viên · Chỉ ảnh đã duyệt mới được dựng hoạt họa)
              </h3>
              <Badge tone={compareData?.has_approved_keyframe ? 'success' : 'warning'}>
                {compareData?.has_approved_keyframe ? 'Đã có Keyframe được duyệt' : 'Chưa duyệt Keyframe'}
              </Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <select
                value={kfStyle}
                onChange={(e) => setKfStyle(e.target.value)}
                className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              >
                {catalog.styles.map((s) => (
                  <option key={s.style_key} value={s.style_key}>{s.label}</option>
                ))}
              </select>

              <select
                value={kfShot}
                onChange={(e) => setKfShot(e.target.value)}
                className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              >
                {catalog.shot_types.map((sh) => (
                  <option key={sh.key} value={sh.key}>{sh.label}</option>
                ))}
              </select>

              <select
                value={kfProvider}
                onChange={(e) => setKfProvider(e.target.value as typeof kfProvider)}
                className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              >
                {catalog.image_providers.map((pr) => (
                  <option key={pr.provider} value={pr.provider}>
                    {pr.provider} ({pr.cost_tier})
                  </option>
                ))}
              </select>
            </div>

            <input
              type="text"
              value={kfPrompt}
              onChange={(e) => setKfPrompt(e.target.value)}
              className="h-9 px-3 rounded bg-elevated border border-border text-on-surface font-body text-body-sm"
              placeholder="Mô tả prompt cho Keyframe..."
            />

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleGenerateKeyframes}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
              >
                <Icon name="collections" className="text-[17px]" />
                <span>{busy === 'gen_kf' ? 'Đang sinh 3 ứng viên...' : 'Tạo 3 ứng viên Keyframe để so sánh'}</span>
              </button>

              <input
                ref={manualFileRef}
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleManualUpload(f);
                  e.target.value = '';
                }}
              />
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => manualFileRef.current?.click()}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-elevated border border-border hover:border-secondary text-on-surface font-label text-label-md"
              >
                <Icon name="upload_file" className="text-[17px]" />
                <span>Nhập ảnh thủ công (Google AI Studio / Flow)</span>
              </button>
            </div>
          </Panel>

          {compareData && compareData.candidates.length > 0 && (
            <Panel className="p-4 flex flex-col gap-3">
              <h4 className="font-headline text-title-sm text-on-surface">
                So sánh ứng viên Keyframe ({compareData.candidates.length})
              </h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {compareData.candidates.slice(0, 6).map((c) => {
                  const isRec = c.id === compareData.recommended_candidate_id;
                  return (
                    <div
                      key={c.id}
                      className={`p-3 rounded border flex flex-col gap-2 ${
                        c.status === 'SELECTED'
                          ? 'border-success bg-success/10'
                          : isRec
                            ? 'border-primary bg-elevated'
                            : 'border-border bg-elevated'
                      }`}
                    >
                      <img
                        src={c.image_url}
                        alt={c.prompt}
                        className="w-full h-56 object-contain rounded bg-black/40 border border-border"
                      />
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <Badge tone={c.status === 'SELECTED' ? 'success' : c.status === 'REJECTED' ? 'error' : 'neutral'}>
                          {c.status} · v{c.generation_version}
                        </Badge>
                        {isRec && <Badge tone="primary">Đề xuất</Badge>}
                      </div>
                      <div className="font-code text-[11px] text-on-surface-muted">
                        {c.provider} · {c.resolution} · Tương phản: {String(c.metrics?.contrast_score ?? 'N/A')}
                      </div>
                      <input
                        type="text"
                        value={revNotes[c.id] ?? c.revision_note ?? ''}
                        onChange={(e) => setRevNotes((prev) => ({ ...prev, [c.id]: e.target.value }))}
                        placeholder="Ghi chú chỉnh sửa (nếu có)..."
                        className="h-8 px-2 rounded bg-panel border border-border text-on-surface text-[12px]"
                      />
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleDecideCandidate(c.id, 'APPROVE')}
                          className="flex-1 h-8 rounded bg-success text-bg font-label text-label-sm"
                        >
                          Duyệt
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDecideCandidate(c.id, 'REVISE')}
                          className="px-2.5 h-8 rounded bg-panel border border-border text-on-surface font-label text-label-sm"
                        >
                          Sửa
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDecideCandidate(c.id, 'REJECT')}
                          className="px-2.5 h-8 rounded bg-panel border border-error/50 text-error font-label text-label-sm"
                        >
                          Loại
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </Panel>
          )}
        </div>
      )}

      {/* TAB 4: Cinematic Look-Dev (13 controls) */}
      {subTab === 'lookdev' && (
        <Panel className="p-4 flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-headline text-title-md text-on-surface">
              Cinematic Look Development (13 thông số ánh sáng &amp; màu sắc chọn lọc)
            </h3>
            <Badge tone="secondary">Tự động tắt Grain/Bloom/DoF ở chế độ Flat Vector sạch</Badge>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {(
              [
                ['exposure', 'Phơi sáng (Exposure)', -1, 1, 0.05],
                ['contrast', 'Tương phản (Contrast)', 0.6, 1.6, 0.02],
                ['saturation', 'Độ bão hòa (Saturation)', 0, 1.8, 0.05],
                ['temperature', 'Nhiệt độ màu (Temperature)', -1, 1, 0.05],
                ['tint', 'Sắc thái (Tint)', -1, 1, 0.05],
                ['bloom', 'Quầng sáng (Bloom)', 0, 1, 0.05],
                ['depth_of_field', 'Độ sâu trường ảnh (DoF)', 0, 1, 0.05],
                ['vignette', 'Tối viền (Vignette)', 0, 1, 0.05],
                ['film_grain', 'Hạt phim (Film Grain)', 0, 1, 0.02],
                ['ambient_lighting', 'Ánh sáng môi trường', 0, 1, 0.05],
                ['shadows', 'Vùng tối (Shadows)', -1, 1, 0.05],
                ['highlights', 'Vùng sáng (Highlights)', -1, 1, 0.05],
              ] as const
            ).map(([k, lbl, min, max, step]) => (
              <label key={k} className="p-3 rounded bg-elevated border border-border flex flex-col gap-1">
                <div className="flex items-center justify-between text-[12px]">
                  <span className="font-label text-on-surface">{lbl}</span>
                  <span className="font-code text-primary">{Number(lookDev[k]).toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={step}
                  value={Number(lookDev[k])}
                  onChange={(e) => setLookDev((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                  className="accent-primary"
                />
              </label>
            ))}
          </div>
        </Panel>
      )}

      {/* TAB 5: Shot Diversity Report & 11-Point Visual QA */}
      {subTab === 'qa' && (
        <div className="flex flex-col gap-4">
          <Panel className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-headline text-title-md text-on-surface">
                Báo cáo Đa dạng Góc máy (15 Shot Types) &amp; Kiểm tra Thị giác 11 Tiêu chí
              </h3>
              <p className="font-body text-body-sm text-on-surface-muted">
                Phát hiện lặp góc máy, kiểm tra độ tương phản, độ phân giải, nhất quán nhân vật và tự động tạo Contact Sheet.
              </p>
            </div>
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleRunVisualQA}
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
            >
              <Icon name="verified" className="text-[18px]" />
              <span>{busy === 'qa' ? 'Đang quét QA...' : 'Chạy Visual QA & Tạo Contact Sheet'}</span>
            </button>
          </Panel>

          {diversityReport && (
            <Panel className="p-4 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <span className="font-headline text-title-sm text-on-surface">
                  Shot Diversity Report — Điểm đa dạng: {diversityReport.diversity_score_pct}%
                </span>
                <Badge tone={diversityReport.status === 'PASS' ? 'success' : diversityReport.status === 'WARNING' ? 'warning' : 'error'}>
                  {diversityReport.status} ({diversityReport.unique_shot_types} góc máy / {diversityReport.unique_styles} phong cách)
                </Badge>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                {diversityReport.scenes.map((sc) => (
                  <div key={sc.scene_code} className="p-2.5 rounded bg-elevated border border-border text-[12px]">
                    <div className="font-label text-on-surface">{sc.scene_code} · {sc.style_key}</div>
                    <div className="font-code text-primary">{sc.shot_type} · {sc.subject_position}</div>
                  </div>
                ))}
              </div>
            </Panel>
          )}

          {qaReport && (
            <Panel className="p-4 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-headline text-title-sm text-on-surface">
                  Kết quả Visual QA 11 tiêu chí
                </span>
                <Badge tone={qaReport.overall_status === 'PASS' ? 'success' : qaReport.overall_status === 'PASS_WITH_WARNINGS' ? 'warning' : 'error'}>
                  {qaReport.overall_status}
                </Badge>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {qaReport.checks.map((ch) => (
                  <div key={ch.check_key} className="p-2.5 rounded bg-elevated border border-border flex items-start justify-between gap-2">
                    <div>
                      <div className="font-label text-label-sm text-on-surface">{ch.label}</div>
                      <div className="font-body text-[12px] text-on-surface-muted">{ch.detail}</div>
                    </div>
                    <Badge tone={ch.status === 'PASS' ? 'success' : ch.status === 'WARNING' ? 'warning' : 'error'}>
                      {ch.status}
                    </Badge>
                  </div>
                ))}
              </div>
              {qaReport.contact_sheet_url && (
                <div className="pt-2 border-t border-border">
                  <span className="font-label text-label-sm text-on-surface-muted block mb-2">CONTACT SHEET</span>
                  <img
                    src={qaReport.contact_sheet_url}
                    alt="Visual QA Contact Sheet"
                    className="max-h-96 rounded border border-border"
                  />
                </div>
              )}
            </Panel>
          )}
        </div>
      )}

      {/* TAB 6: 3-Style Showcase & Render */}
      {subTab === 'showcase' && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          <Panel className="xl:col-span-6 p-4 flex flex-col gap-4">
            <h3 className="font-headline text-title-md text-on-surface">
              Showcase 3 Phong Cách Thực Sự Khác Biệt (Scene A / B / C)
            </h3>
            <ul className="text-body-sm text-on-surface-muted flex flex-col gap-1.5 list-disc pl-5">
              <li><strong>Cảnh A — Flat Vector Music Video:</strong> đồ họa phẳng 2D tương phản mạnh, đoàn tàu sáng tạo, chữ động tiếng Việt (tắt grain/bloom).</li>
              <li><strong>Cảnh B — 2.5D Cinematic Illustration:</strong> 6 lớp parallax chiều sâu độc lập, ánh sáng hoàng hôn ấm, sương khí quyển &amp; đèn lồng bay.</li>
              <li><strong>Cảnh C — Premium 3D Cartoon:</strong> nhân vật &amp; thế giới 3D Three.js tạo khối mềm, ánh sáng studio 3 điểm &amp; camera Orbit 3D.</li>
            </ul>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleBuildShowcase(true)}
                className="h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md"
              >
                Dựng 3 Phong Cách (Bật cổng Keyframe đã duyệt)
              </button>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleBuildShowcase(false)}
                className="h-9 px-3.5 rounded bg-elevated border border-border text-on-surface font-label text-label-sm"
              >
                Dựng nhanh bản mẫu
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-border">
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleRenderShowcase('PREVIEW_720P')}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-secondary text-bg font-label text-label-md"
              >
                <Icon name="preview" className="text-[18px]" />
                <span>{busy === 'render_PREVIEW_720P' ? 'Đang render 720p...' : 'Render Preview 720p (15fps)'}</span>
              </button>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => handleRenderShowcase('FINAL_1080P')}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-success text-bg font-label text-label-md"
              >
                <Icon name="movie" className="text-[18px]" />
                <span>{busy === 'render_FINAL_1080P' ? 'Đang render 1080×1920...' : 'Render Final 1080×1920 (30fps)'}</span>
              </button>
            </div>

            {lastRender && (
              <div className="p-3 rounded bg-elevated border border-success/40 flex items-center justify-between gap-2 text-[12px]">
                <span className="font-code text-success">
                  Đã xuất: {String(lastRender.title ?? '')} ({String(lastRender.target_width)}×{String(lastRender.target_height)})
                </span>
                <Link to="/video-library" className="font-label text-primary hover:underline">
                  Thư viện video →
                </Link>
              </div>
            )}
          </Panel>

          <Panel className="xl:col-span-6 p-4 flex flex-col gap-3">
            <span className="font-headline text-title-sm text-on-surface">Xem trước hoạt họa 3 Phong Cách</span>
            {previewProps ? (
              <div className="w-full rounded overflow-hidden border border-border bg-black flex justify-center">
                <Player
                  component={AIContentStudioVideo}
                  inputProps={previewProps}
                  durationInFrames={totalFrames}
                  compositionWidth={previewProps.width}
                  compositionHeight={previewProps.height}
                  fps={previewProps.fps}
                  controls
                  loop
                  style={{
                    height: 520,
                    aspectRatio: `${previewProps.width} / ${previewProps.height}`,
                  }}
                />
              </div>
            ) : (
              <div className="h-64 rounded bg-elevated border border-dashed border-border flex items-center justify-center text-on-surface-muted text-body-sm">
                Nhấn "Dựng 3 Phong Cách" để xem trước trực tiếp
              </div>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
