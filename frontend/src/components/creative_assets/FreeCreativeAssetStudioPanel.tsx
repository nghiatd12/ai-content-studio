import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiClientError } from '../../api/client';
import type {
  CreativeAssetItem,
  CreativeAssetStudioWorkspaceData,
  ImagePromptBuildResponse,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, LoadingCard, Panel } from '../ui/Primitives';

interface Props {
  projectId: string;
  projectTitle: string;
  onSuccess: (msg: string) => void;
}

const ROLE_OPTIONS = [
  ['CHARACTER', 'Nhân vật chính (Character)'],
  ['CHARACTER_SHEET', 'Bảng tham chiếu nhân vật (Reference Sheet)'],
  ['EXPRESSION', 'Biểu cảm khuôn mặt (Expression)'],
  ['POSE', 'Tư thế hành động (Pose)'],
  ['ENVIRONMENT_BG', 'Bối cảnh nền sau (Background)'],
  ['ENVIRONMENT_MG', 'Lớp trung cảnh (Midground)'],
  ['ENVIRONMENT_FG', 'Lớp tiền cảnh (Foreground)'],
  ['OBJECT', 'Đối tượng minh họa (Object)'],
  ['PROP', 'Đạo cụ (Prop)'],
  ['ILLUSTRATION', 'Tranh minh họa (Illustration)'],
] as const;

const ORIGIN_OPTIONS = [
  ['IMPORTED_AI_IMAGE', 'Ảnh AI nhập thủ công (Gemini / Firefly)'],
  ['INKSCAPE_SVG', 'Vector SVG (Inkscape)'],
  ['PROGRAMMATIC_SVG', 'SVG lập trình'],
  ['KRITA_RASTER', 'Ảnh vẽ tay Krita (PNG/WEBP)'],
  ['USER_UPLOAD', 'Tệp người dùng tải lên'],
  ['LOCAL_ASSET', 'Tài nguyên cục bộ'],
] as const;

export function FreeCreativeAssetStudioPanel({ projectId, projectTitle, onSuccess }: Props) {
  const [ws, setWs] = useState<CreativeAssetStudioWorkspaceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Prompt builder state
  const [providerKey, setProviderKey] = useState('google_ai_studio_manual');
  const [assetRole, setAssetRole] = useState('CHARACTER');
  const [subjectName, setSubjectName] = useState('Kỹ sư Minh');
  const [description, setDescription] = useState('Nhân vật hướng dẫn 2D mặc áo xanh, đội mũ vàng, viền nét rõ ràng');
  const [aspectRatio, setAspectRatio] = useState('9:16');
  const [lightingVariant, setLightingVariant] = useState<'NEUTRAL' | 'DAY' | 'SUNSET' | 'NIGHT'>('DAY');
  const [bibleId, setBibleId] = useState('');
  const [expressionTag, setExpressionTag] = useState('FRIENDLY');
  const [poseTag, setPoseTag] = useState('POINTING');
  const [builtPrompt, setBuiltPrompt] = useState<ImagePromptBuildResponse | null>(null);

  // Import upload metadata
  const [importTitle, setImportTitle] = useState('');
  const [importOrigin, setImportOrigin] = useState('IMPORTED_AI_IMAGE');
  const [importModel, setImportModel] = useState('');
  const [importLicense, setImportLicense] = useState('');
  const [commercialStatus, setCommercialStatus] = useState('UNVERIFIED');
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // SVG Character quick creator
  const [svgShirt, setSvgShirt] = useState('#2563EB');
  const [svgHat, setSvgHat] = useState('#FACC15');

  // Bind scene selector
  const [bindSceneId, setBindSceneId] = useState('');

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getCreativeAssetWorkspace(projectId);
      setWs(data);
      if (data.scenes.length > 0 && !bindSceneId) setBindSceneId(data.scenes[0].id);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tải Kho Tài Nguyên Miễn Phí.');
    } finally {
      setLoading(false);
    }
  }, [projectId, bindSceneId]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const handleBuildPrompt = async () => {
    setBusy('prompt');
    setError(null);
    try {
      const res = await api.buildCreativeImagePrompt(projectId, {
        provider_key: providerKey,
        asset_role: assetRole,
        subject_name: subjectName,
        description,
        aspect_ratio: aspectRatio,
        lighting_variant: lightingVariant,
        bible_id: bibleId || null,
        expression_tag: expressionTag || null,
        pose_tag: poseTag || null,
      });
      setBuiltPrompt(res);
      onSuccess('Đã tạo prompt chuẩn hóa. Sao chép prompt và mở công cụ web miễn phí để tạo ảnh!');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo prompt.');
    } finally {
      setBusy(null);
    }
  };

  const uploadFile = async (file: File) => {
    setBusy('import');
    setError(null);
    try {
      const autoOrigin = file.name.toLowerCase().endsWith('.svg') ? 'INKSCAPE_SVG' : importOrigin;
      const created = await api.importCreativeAsset(projectId, file, {
        title: importTitle.trim() || file.name,
        asset_role: assetRole,
        asset_origin: autoOrigin,
        provider: providerKey,
        model: importModel,
        source_url: builtPrompt?.website_url || '',
        original_prompt: builtPrompt?.prompt_en || description,
        license_note: importLicense,
        commercial_usage_status: commercialStatus,
        aspect_ratio: aspectRatio,
        bible_id: bibleId,
        expression_tag: expressionTag,
        pose_tag: poseTag,
        lighting_variant: lightingVariant,
      });
      onSuccess(`Đã nhập "${created.title}" (${created.width}×${created.height}) và chạy Image QA 6 tiêu chí.`);
      setImportTitle('');
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể nhập tệp ảnh/SVG.');
    } finally {
      setBusy(null);
    }
  };

  const handleCreateSvgCharacter = async () => {
    setBusy('svg_char');
    setError(null);
    try {
      const created = await api.generateProgrammaticSvgCharacter(projectId, {
        bible_id: bibleId || null,
        title: `${subjectName || 'Nhân vật'} SVG (${poseTag})`,
        shirt_color: svgShirt,
        hat_color: svgHat,
        pose_tag: poseTag,
        expression_tag: expressionTag,
      });
      onSuccess(`Đã tạo nhân vật SVG phân lớp tương thích Inkscape: "${created.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo nhân vật SVG.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveAsset = async (item: CreativeAssetItem, status: 'APPROVED' | 'REJECTED') => {
    setBusy(`approve-${item.id}`);
    try {
      await api.patchCreativeAssetMetadata(item.id, { approval_status: status });
      onSuccess(status === 'APPROVED' ? `Đã duyệt tài nguyên "${item.title}".` : `Đã từ chối "${item.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể cập nhật trạng thái duyệt.');
    } finally {
      setBusy(null);
    }
  };

  const handleExportTransparentPng = async (item: CreativeAssetItem) => {
    setBusy(`png-${item.id}`);
    try {
      const out = await api.exportSvgToTransparentPng(item.id, 1024, 1024);
      onSuccess(`Đã xuất PNG nền trong suốt (RGBA 1024×1024): "${out.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể xuất PNG trong suốt.');
    } finally {
      setBusy(null);
    }
  };

  const handleRemoveBackdrop = async (item: CreativeAssetItem) => {
    setBusy(`bg-${item.id}`);
    try {
      const out = await api.removeBackdropFreeLocal(item.id, 34);
      onSuccess(`Đã tách nền cục bộ miễn phí thành công: "${out.title}".`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tách nền cục bộ.');
    } finally {
      setBusy(null);
    }
  };

  const handleBindEnvironment = async (item: CreativeAssetItem) => {
    if (!bindSceneId) return;
    setBusy(`bind-${item.id}`);
    setError(null);
    try {
      await api.bindApprovedEnvironmentToScene(projectId, item.id, bindSceneId);
      onSuccess(`Đã gắn bối cảnh đã duyệt "${item.title}" vào phân cảnh.`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Cần duyệt bối cảnh (APPROVED) trước khi gắn vào cảnh.');
    } finally {
      setBusy(null);
    }
  };

  if (loading) return <LoadingCard label="Đang tải Kho Tài Nguyên Miễn Phí (Ảnh / SVG / Nhân vật / Bối cảnh)..." />;

  return (
    <div className="flex flex-col gap-5">
      {error && <ErrorBanner message={error} onRetry={loadWorkspace} />}

      {/* Policy Banner */}
      <Panel className="p-4 border-success/40 bg-panel flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="success">FREE_ONLY · 0 USD API</Badge>
            <Badge tone="primary">Human-in-the-loop · Không Scraping</Badge>
            <Badge tone="secondary">Inkscape SVG &amp; Krita Handoff</Badge>
          </div>
          <h2 className="font-headline text-title-lg text-on-surface mt-2">
            Kho Tài Nguyên Sáng Tạo Miễn Phí — {projectTitle}
          </h2>
          <p className="font-body text-body-sm text-on-surface-muted mt-1">
            Tạo prompt &amp; nhập ảnh thủ công từ Google Gemini / AI Studio / Adobe Firefly, chỉnh sửa SVG Inkscape, tách nền cục bộ nhẹ RAM, liên kết Character Studio &amp; Environment Studio kèm Image QA 6 tiêu chí.
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href="https://inkscape.org/"
            target="_blank"
            rel="noreferrer"
            className="px-3 py-1.5 rounded bg-elevated border border-border text-label-sm text-on-surface hover:border-primary"
          >
            Mở Inkscape.org ↗
          </a>
          <a
            href="https://krita.org/"
            target="_blank"
            rel="noreferrer"
            className="px-3 py-1.5 rounded bg-elevated border border-border text-label-sm text-on-surface hover:border-primary"
          >
            Mở Krita.org ↗
          </a>
        </div>
      </Panel>

      {/* Grid: Prompt Builder + Drag-and-Drop Import */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-4 flex flex-col gap-3">
          <h3 className="font-headline text-title-md text-on-surface">
            1. Tạo Prompt &amp; Chọn nguồn miễn phí (Ảnh / Nhân vật / Bối cảnh)
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Nguồn tạo ảnh
              <select
                value={providerKey}
                onChange={(e) => setProviderKey(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                {(ws?.providers ?? []).map((p) => (
                  <option key={p.provider_key} value={p.provider_key} disabled={!p.is_free_only_allowed}>
                    [{p.provider_category}] {p.display_name}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Vai trò tài nguyên (Character / Environment)
              <select
                value={assetRole}
                onChange={(e) => setAssetRole(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                {ROLE_OPTIONS.map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Tên chủ thể / Nhân vật / Bối cảnh
              <input
                value={subjectName}
                onChange={(e) => setSubjectName(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              />
            </label>

            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Tỉ lệ &amp; Ánh sáng (Day / Sunset / Night)
              <div className="flex gap-2">
                <select
                  value={aspectRatio}
                  onChange={(e) => setAspectRatio(e.target.value)}
                  className="h-9 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm flex-1"
                >
                  <option value="9:16">9:16 (Dọc)</option>
                  <option value="16:9">16:9 (Ngang)</option>
                  <option value="1:1">1:1 (Vuông)</option>
                </select>
                <select
                  value={lightingVariant}
                  onChange={(e) => setLightingVariant(e.target.value as 'NEUTRAL' | 'DAY' | 'SUNSET' | 'NIGHT')}
                  className="h-9 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm flex-1"
                >
                  <option value="DAY">Ban ngày (DAY)</option>
                  <option value="SUNSET">Hoàng hôn (SUNSET)</option>
                  <option value="NIGHT">Ban đêm (NIGHT)</option>
                  <option value="NEUTRAL">Trung tính</option>
                </select>
              </div>
            </label>

            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Liên kết Character / Environment Bible
              <select
                value={bibleId}
                onChange={(e) => setBibleId(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                <option value="">-- Không gắn Bible --</option>
                {(ws?.character_bibles ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    [Nhân vật] {b.name}
                  </option>
                ))}
                {(ws?.environment_bibles ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    [Bối cảnh] {b.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Biểu cảm / Tư thế (Character Studio)
              <div className="flex gap-2">
                <input
                  value={expressionTag}
                  onChange={(e) => setExpressionTag(e.target.value)}
                  placeholder="Biểu cảm"
                  className="h-9 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm flex-1"
                />
                <input
                  value={poseTag}
                  onChange={(e) => setPoseTag(e.target.value)}
                  placeholder="Tư thế"
                  className="h-9 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm flex-1"
                />
              </div>
            </label>
          </div>

          <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
            Mô tả chi tiết
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="p-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
            />
          </label>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleBuildPrompt}
              disabled={busy !== null}
              className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90"
            >
              {busy === 'prompt' ? 'Đang tạo prompt...' : 'Tạo Prompt chuẩn hóa'}
            </button>
            <button
              type="button"
              onClick={handleCreateSvgCharacter}
              disabled={busy !== null}
              className="px-3.5 py-2 rounded bg-elevated border border-info/50 text-info font-label text-label-md hover:bg-info/10"
            >
              + Tạo nhân vật SVG Inkscape (Cục bộ)
            </button>
            <div className="flex items-center gap-1.5 text-label-sm text-on-surface-muted ml-auto">
              <span>Áo</span>
              <input type="color" value={svgShirt} onChange={(e) => setSvgShirt(e.target.value)} className="w-7 h-7 rounded bg-transparent" />
              <span>Mũ</span>
              <input type="color" value={svgHat} onChange={(e) => setSvgHat(e.target.value)} className="w-7 h-7 rounded bg-transparent" />
            </div>
          </div>

          {builtPrompt && (
            <div className="p-3 rounded bg-elevated border border-primary/40 flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-sm text-primary">{builtPrompt.provider_display_name}</span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(builtPrompt.prompt_en);
                      onSuccess('Đã sao chép prompt vào clipboard!');
                    }}
                    className="px-2.5 py-1 rounded bg-primary/20 text-primary text-label-sm"
                  >
                    Sao chép Prompt
                  </button>
                  {builtPrompt.website_url && (
                    <a
                      href={builtPrompt.website_url}
                      target="_blank"
                      rel="noreferrer"
                      className="px-2.5 py-1 rounded bg-success/20 text-success text-label-sm"
                    >
                      Mở trang tạo ảnh ↗
                    </a>
                  )}
                </div>
              </div>
              <pre className="whitespace-pre-wrap font-mono text-[12px] text-on-surface bg-surface p-2 rounded border border-border">
                {builtPrompt.prompt_en}
              </pre>
              <p className="text-[12px] text-on-surface-muted">{builtPrompt.download_guidance_vi}</p>
              <p className="text-[11px] text-warning">{builtPrompt.license_warning_vi}</p>
            </div>
          )}
        </Panel>

        {/* Right: Drag-and-Drop Import & Metadata */}
        <Panel className="p-4 flex flex-col gap-3">
          <h3 className="font-headline text-title-md text-on-surface">
            2. Kéo-thả nhập ảnh / SVG &amp; Ghi nhận Metadata bản quyền
          </h3>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              const f = e.dataTransfer.files?.[0];
              if (f) void uploadFile(f);
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`cursor-pointer p-6 rounded-lg border-2 border-dashed text-center transition-colors ${
              isDragging ? 'border-primary bg-primary/10' : 'border-border bg-elevated hover:border-primary/60'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".png,.jpg,.jpeg,.webp,.svg"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void uploadFile(f);
                e.target.value = '';
              }}
            />
            <Icon name="upload_file" className="text-[32px] text-primary mx-auto" />
            <p className="font-label text-label-md text-on-surface mt-2">
              {busy === 'import' ? 'Đang nhập & chạy Image QA...' : 'Kéo-thả ảnh PNG / JPG / WEBP / SVG vào đây hoặc bấm để chọn tệp'}
            </p>
            <p className="text-[12px] text-on-surface-muted mt-1">
              Tự động đo độ phân giải, tỉ lệ, kênh Alpha trong suốt, layer Inkscape SVG và kiểm tra Image QA 6 tiêu chí.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Tên tài nguyên
              <input
                value={importTitle}
                onChange={(e) => setImportTitle(e.target.value)}
                placeholder="VD: Kỹ sư Minh - Mặt chính diện"
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Phân biệt nguồn gốc (AI Raster vs SVG)
              <select
                value={importOrigin}
                onChange={(e) => setImportOrigin(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                {ORIGIN_OPTIONS.map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Model (nếu biết)
              <input
                value={importModel}
                onChange={(e) => setImportModel(e.target.value)}
                placeholder="VD: Gemini Web / Firefly Free"
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
              Trạng thái quyền thương mại (Không tự mặc định)
              <select
                value={commercialStatus}
                onChange={(e) => setCommercialStatus(e.target.value)}
                className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                <option value="UNVERIFIED">UNVERIFIED (Chưa xác minh)</option>
                <option value="PERSONAL_ONLY">PERSONAL_ONLY (Chỉ thử nghiệm cá nhân)</option>
                <option value="ALLOWED_WITH_ATTRIBUTION">ALLOWED_WITH_ATTRIBUTION (Cần ghi nguồn)</option>
                <option value="COMMERCIAL_VERIFIED">COMMERCIAL_VERIFIED (Đã xác minh quyền thương mại)</option>
              </select>
            </label>
          </div>
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-muted">
            Ghi chú giấy phép (License Note)
            <input
              value={importLicense}
              onChange={(e) => setImportLicense(e.target.value)}
              placeholder="Ghi rõ điều khoản nguồn hoặc tự vẽ trên Inkscape/Krita..."
              className="h-9 px-2.5 rounded bg-elevated border border-border text-on-surface text-body-sm"
            />
          </label>
        </Panel>
      </div>

      {/* Asset Library Grid */}
      <Panel className="p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-headline text-title-md text-on-surface">
            3. Thư viện tài nguyên dự án ({ws?.assets.length ?? 0} mục) — Character &amp; Environment Studio
          </h3>
          {(ws?.scenes.length ?? 0) > 0 && (
            <div className="flex items-center gap-2 text-label-sm text-on-surface-muted">
              <span>Cảnh đích gắn bối cảnh:</span>
              <select
                value={bindSceneId}
                onChange={(e) => setBindSceneId(e.target.value)}
                className="h-8 px-2 rounded bg-elevated border border-border text-on-surface text-body-sm"
              >
                {(ws?.scenes ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    SC-{String(s.scene_order).padStart(2, '0')} · {s.title}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {(ws?.assets.length ?? 0) === 0 ? (
          <p className="text-body-sm text-on-surface-muted">
            Chưa có tài nguyên nào. Hãy kéo-thả ảnh/SVG hoặc bấm "+ Tạo nhân vật SVG Inkscape (Cục bộ)" ở trên.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {(ws?.assets ?? []).map((item) => {
              const isSvg = item.mime_type.includes('svg');
              return (
                <div key={item.id} className="rounded-lg border border-border bg-elevated p-3 flex flex-col gap-2.5">
                  <div className="relative h-44 rounded bg-[#101216] border border-border flex items-center justify-center overflow-hidden">
                    <img
                      src={item.asset_url}
                      alt={item.title}
                      className="max-h-full max-w-full object-contain"
                    />
                    <div className="absolute top-2 left-2 flex flex-wrap gap-1">
                      <Badge tone={item.asset_origin === 'IMPORTED_AI_IMAGE' ? 'warning' : 'secondary'}>
                        {item.origin_badge_vi}
                      </Badge>
                    </div>
                    <div className="absolute top-2 right-2">
                      <Badge tone={item.approval_status === 'APPROVED' ? 'success' : item.approval_status === 'REJECTED' ? 'error' : 'neutral'}>
                        {item.approval_status}
                      </Badge>
                    </div>
                  </div>

                  <div>
                    <div className="font-label text-label-md text-on-surface truncate">{item.title}</div>
                    <div className="font-mono text-[11px] text-on-surface-muted mt-0.5">
                      {item.asset_role} · {item.width}×{item.height} ({item.aspect_ratio}) · v{item.version_no} ·{' '}
                      {item.has_transparency ? 'Alpha ✓' : 'Nền đặc'} · {item.lighting_variant}
                    </div>
                    <div className="text-[11px] text-on-surface-muted mt-1">
                      Provider: <span className="text-on-surface">{item.provider}</span> ({item.provider_category}) · Commercial:{' '}
                      <span className="text-warning">{item.commercial_usage_status}</span>
                    </div>
                  </div>

                  {/* Image QA mini pills */}
                  {item.qa_report?.checks && (
                    <div className="flex flex-wrap gap-1">
                      {item.qa_report.checks.map((c) => (
                        <span
                          key={c.check_key}
                          title={c.detail_vi}
                          className={`px-1.5 py-0.5 rounded text-[10px] font-mono ${
                            c.status === 'PASS'
                              ? 'bg-success/15 text-success'
                              : c.status === 'WARN'
                                ? 'bg-warning/15 text-warning'
                                : 'bg-danger/15 text-danger'
                          }`}
                        >
                          {c.check_key}: {c.status}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Actions */}
                  <div className="flex flex-wrap gap-1.5 pt-1 border-t border-border">
                    {item.approval_status !== 'APPROVED' && (
                      <button
                        type="button"
                        onClick={() => handleApproveAsset(item, 'APPROVED')}
                        disabled={busy !== null}
                        className="px-2.5 py-1 rounded bg-success/20 text-success text-label-sm hover:bg-success/30"
                      >
                        Duyệt
                      </button>
                    )}
                    {isSvg ? (
                      <>
                        <button
                          type="button"
                          onClick={() => handleExportTransparentPng(item)}
                          disabled={busy !== null}
                          className="px-2.5 py-1 rounded bg-info/20 text-info text-label-sm hover:bg-info/30"
                        >
                          Xuất PNG trong suốt
                        </button>
                        <a
                          href={item.asset_url}
                          download={`${item.title}.svg`}
                          className="px-2.5 py-1 rounded bg-panel border border-border text-on-surface text-label-sm"
                        >
                          Tải SVG (Inkscape)
                        </a>
                      </>
                    ) : (
                      !item.has_transparency && (
                        <button
                          type="button"
                          onClick={() => handleRemoveBackdrop(item)}
                          disabled={busy !== null}
                          className="px-2.5 py-1 rounded bg-primary/20 text-primary text-label-sm hover:bg-primary/30"
                        >
                          Tách nền cục bộ (Free)
                        </button>
                      )
                    )}
                    {item.asset_role.startsWith('ENVIRONMENT') && bindSceneId && (
                      <button
                        type="button"
                        onClick={() => handleBindEnvironment(item)}
                        disabled={busy !== null}
                        className="px-2.5 py-1 rounded bg-elevated border border-primary/50 text-primary text-label-sm"
                      >
                        Gắn vào Cảnh
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Panel>
    </div>
  );
}
